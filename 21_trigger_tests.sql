-- ЛР2, завдання 3. Перевірка тригера trg_lineups_headliner.
-- Виконувати ПО ОДНОМУ блоку: виділити блок мишкою -> F5 -> зробити скріншот результату.
-- Щоб не залежати від випадкових даних, створюємо окремий тестовий фестиваль і трьох виконавців.

-- ===== Підготовка =====
INSERT INTO festivals (title, city, event_date, organizer_id)
VALUES ('Trigger Test Fest', 'Київ', '2027-07-10', (SELECT MIN(id) FROM organizers));

INSERT INTO artists (name, genre, country) VALUES
    ('Test Star', 'Pop', 'Україна'),
    ('Test Band One', 'Rock', 'Україна'),
    ('Test Band Two', 'Indie', 'Польща'),
    ('Test Band Three', 'Jazz', 'Франція');

-- Початкові дані: у фестивалю ще немає жодного виступу
SELECT f.id, f.title, COUNT(l.id) AS performances
FROM festivals f LEFT JOIN lineups l ON l.festival_id = f.id
WHERE f.title = 'Trigger Test Fest'
GROUP BY f.id, f.title;


-- ===== Приклад 1. INSERT хедлайнера в порожній фестиваль (гранична ситуація) =====
-- Звичайних виступів ще немає -> ділення на нуль -> блок EXCEPTION -> перевірку пропущено
INSERT INTO lineups (festival_id, artist_id, stage_name, fee_amount, is_headliner)
VALUES ((SELECT id FROM festivals WHERE title = 'Trigger Test Fest'),
        (SELECT id FROM artists WHERE name = 'Test Star'),
        'Main Stage', 300000, true);

SELECT id, lineup_id, operation, old_fee, new_fee, avg_regular, message
FROM lineup_log
WHERE festival_id = (SELECT id FROM festivals WHERE title = 'Trigger Test Fest')
ORDER BY id;


-- ===== Приклад 2. INSERT двох звичайних виступів =====
INSERT INTO lineups (festival_id, artist_id, stage_name, fee_amount, is_headliner)
VALUES ((SELECT id FROM festivals WHERE title = 'Trigger Test Fest'),
        (SELECT id FROM artists WHERE name = 'Test Band One'), 'Club Stage', 100000, false),
       ((SELECT id FROM festivals WHERE title = 'Trigger Test Fest'),
        (SELECT id FROM artists WHERE name = 'Test Band Two'), 'Open Air', 200000, false);

SELECT id, lineup_id, operation, old_fee, new_fee, avg_regular, message
FROM lineup_log
WHERE festival_id = (SELECT id FROM festivals WHERE title = 'Trigger Test Fest')
ORDER BY id;


-- ===== Приклад 3. UPDATE: гонорар хедлайнера знизили нижче середнього (150000) =====
-- Курсор рахує середній гонорар звичайних виступів, IF виявляє порушення,
-- тригер окремим UPDATE знімає позначку хедлайнера (сам NEW в AFTER-тригері змінити не можна)
UPDATE lineups SET fee_amount = 50000
WHERE artist_id = (SELECT id FROM artists WHERE name = 'Test Star')
  AND festival_id = (SELECT id FROM festivals WHERE title = 'Trigger Test Fest');

SELECT a.name, l.stage_name, l.fee_amount, l.is_headliner
FROM lineups l JOIN artists a ON a.id = l.artist_id
WHERE l.festival_id = (SELECT id FROM festivals WHERE title = 'Trigger Test Fest')
ORDER BY l.id;

SELECT id, lineup_id, operation, old_fee, new_fee, avg_regular, message
FROM lineup_log
WHERE festival_id = (SELECT id FROM festivals WHERE title = 'Trigger Test Fest')
ORDER BY id;


-- ===== Приклад 4. INSERT хедлайнера з достатнім гонораром =====
INSERT INTO lineups (festival_id, artist_id, stage_name, fee_amount, is_headliner)
VALUES ((SELECT id FROM festivals WHERE title = 'Trigger Test Fest'),
        (SELECT id FROM artists WHERE name = 'Test Band Three'), 'Main Stage', 400000, true);

SELECT id, lineup_id, operation, old_fee, new_fee, avg_regular, message
FROM lineup_log
WHERE festival_id = (SELECT id FROM festivals WHERE title = 'Trigger Test Fest')
ORDER BY id;


-- ===== Приклад 5. UPDATE, який нічого не змінює, у журнал не потрапляє =====
SELECT COUNT(*) AS log_rows_before FROM lineup_log;

UPDATE lineups SET fee_amount = fee_amount
WHERE festival_id = (SELECT id FROM festivals WHERE title = 'Trigger Test Fest');

SELECT COUNT(*) AS log_rows_after FROM lineup_log;


-- ===== Прибирання після перевірки (за бажанням) =====
-- DELETE FROM festivals WHERE title = 'Trigger Test Fest';   -- виступи видаляться каскадно
-- DELETE FROM artists WHERE name LIKE 'Test %';
