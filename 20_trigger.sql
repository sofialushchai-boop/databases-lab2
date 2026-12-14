-- ЛР2, завдання 3. Тригер AFTER INSERT OR UPDATE на таблиці lineups (варіант 20).
-- Правило: хедлайнер фестивалю має отримувати гонорар не менший за середній гонорар
-- звичайних (не хедлайнерських) виступів цього самого фестивалю.
-- Якщо правило порушено, тригер знімає позначку хедлайнера, а в журнал пише попередження.
-- Кожну вставку і зміну гонорару, сцени чи позначки тригер записує в журнал lineup_log.
-- Виконувати в pgAdmin 4: база festival -> Query Tool -> вставити весь файл -> F5

-- 1. Журнал змін виступів
CREATE TABLE IF NOT EXISTS lineup_log (
    id           SERIAL        PRIMARY KEY,
    lineup_id    INTEGER       NOT NULL,
    festival_id  INTEGER       NOT NULL,
    operation    VARCHAR(10)   NOT NULL,          -- INSERT або UPDATE
    old_fee      NUMERIC(10,2),                   -- для INSERT порожнє
    new_fee      NUMERIC(10,2) NOT NULL,
    avg_regular  NUMERIC(10,2),                   -- середній гонорар звичайних виступів
    message      TEXT          NOT NULL,
    logged_at    TIMESTAMP     NOT NULL DEFAULT clock_timestamp()
);

-- 2. Тригерна функція
CREATE OR REPLACE FUNCTION lineups_headliner_check()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    -- курсор: усі інші виступи того самого фестивалю
    cur_lineups CURSOR (f_id INTEGER, own_id INTEGER) FOR
        SELECT fee_amount, is_headliner
        FROM lineups
        WHERE festival_id = f_id AND id <> own_id;
    rec          RECORD;
    regular_sum  NUMERIC := 0;   -- сума гонорарів звичайних виступів
    regular_cnt  INTEGER := 0;   -- кількість звичайних виступів
    headliners   INTEGER := 0;   -- скільки ще хедлайнерів на фестивалі
    avg_fee      NUMERIC;        -- середній гонорар звичайних виступів
    msg          TEXT;
BEGIN
    -- UPDATE, який не змінив ні гонорар, ні позначку, ні сцену, ні фестиваль, не логуємо
    IF TG_OP = 'UPDATE'
       AND NEW.fee_amount = OLD.fee_amount
       AND NEW.is_headliner = OLD.is_headliner
       AND NEW.stage_name = OLD.stage_name
       AND NEW.festival_id = OLD.festival_id THEN
        RETURN NULL;
    END IF;

    -- Перебираємо курсором виступи фестивалю і рахуємо суму та кількість звичайних
    OPEN cur_lineups(NEW.festival_id, NEW.id);
    LOOP
        FETCH cur_lineups INTO rec;
        EXIT WHEN NOT FOUND;
        IF rec.is_headliner THEN
            headliners := headliners + 1;
        ELSE
            regular_sum := regular_sum + rec.fee_amount;
            regular_cnt := regular_cnt + 1;
        END IF;
    END LOOP;
    CLOSE cur_lineups;

    -- Середній гонорар. Якщо звичайних виступів ще немає, ділення на нуль
    -- перехоплюємо і вважаємо, що порівнювати немає з чим.
    BEGIN
        avg_fee := ROUND(regular_sum / regular_cnt, 2);
    EXCEPTION
        WHEN division_by_zero THEN
            avg_fee := NULL;
    END;

    -- Текст запису в журналі залежить від події
    CASE TG_OP
        WHEN 'INSERT' THEN
            msg := format('Додано виступ, гонорар %s', NEW.fee_amount);
        WHEN 'UPDATE' THEN
            IF NEW.fee_amount <> OLD.fee_amount THEN
                msg := format('Змінено гонорар %s -> %s', OLD.fee_amount, NEW.fee_amount);
            ELSIF NEW.is_headliner <> OLD.is_headliner THEN
                msg := CASE WHEN NEW.is_headliner THEN 'Виступ позначено як хедлайнер'
                            ELSE 'Знято позначку хедлайнера' END;
            ELSE
                msg := format('Змінено сцену або фестиваль (сцена %s)', NEW.stage_name);
            END IF;
    END CASE;

    -- Перевірка правила для хедлайнера
    IF NEW.is_headliner THEN
        IF avg_fee IS NULL THEN
            msg := msg || '. Хедлайнер; звичайних виступів ще немає, перевірку пропущено';
        ELSIF NEW.fee_amount < avg_fee THEN
            -- AFTER-тригер не може змінити NEW (рядок уже записано),
            -- тому виправляємо рядок окремою командою UPDATE
            UPDATE lineups SET is_headliner = false WHERE id = NEW.id;
            msg := msg || format('. УВАГА: гонорар хедлайнера менший за середній (%s), '
                                 || 'позначку хедлайнера знято', avg_fee);
        ELSE
            msg := msg || format('. Хедлайнер підтверджено (середній гонорар %s, інших хедлайнерів %s)',
                                 avg_fee, headliners);
        END IF;
    END IF;

    INSERT INTO lineup_log (lineup_id, festival_id, operation, old_fee, new_fee, avg_regular, message)
    VALUES (NEW.id, NEW.festival_id, TG_OP,
            CASE WHEN TG_OP = 'UPDATE' THEN OLD.fee_amount END,
            NEW.fee_amount, avg_fee, msg);

    RETURN NULL;  -- для AFTER-тригера результат ігнорується
END;
$$;

-- 3. Тригер: після вставки або зміни кожного рядка таблиці lineups
DROP TRIGGER IF EXISTS trg_lineups_headliner ON lineups;
CREATE TRIGGER trg_lineups_headliner
AFTER INSERT OR UPDATE ON lineups
FOR EACH ROW
EXECUTE FUNCTION lineups_headliner_check();
