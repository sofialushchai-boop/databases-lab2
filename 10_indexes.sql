-- ЛР2, завдання 2. Дослідження індексів GIN і BRIN (варіант 20).
-- Виконувати в pgAdmin 4 ПО ОДНОМУ кроку: виділити запит -> F5.
-- Кожен EXPLAIN запускати 3 рази і записувати Execution Time (беремо середнє).

-- ===== Крок 0. Скільки даних і оновлення статистики =====
SELECT 'artists' AS table_name, COUNT(*) FROM artists
UNION ALL SELECT 'lineups', COUNT(*) FROM lineups
UNION ALL SELECT 'festivals', COUNT(*) FROM festivals;

ANALYZE;

-- Наскільки фізичний порядок рядків збігається з порядком значень (від -1 до 1)
SELECT attname, correlation
FROM pg_stats
WHERE tablename = 'lineups' AND attname IN ('id', 'fee_amount');


-- ===== Крок 1. Запити ДО створення індексів =====

-- Запит 1 (GIN). Скільки виконавців з назвою, де є слова «Neon» і «Rivers», у кожному жанрі
EXPLAIN (ANALYZE, BUFFERS)
SELECT genre, COUNT(*) AS artists_count
FROM artists
WHERE to_tsvector('simple', name) @@ to_tsquery('simple', 'neon & rivers')
GROUP BY genre
ORDER BY artists_count DESC;

-- Запит 2 (GIN). Останні виступи українських гуртів «Silent Waves» (з'єднання і сортування)
EXPLAIN (ANALYZE, BUFFERS)
SELECT a.name, f.title, f.event_date, l.fee_amount
FROM artists a
JOIN lineups l ON l.artist_id = a.id
JOIN festivals f ON f.id = l.festival_id
WHERE to_tsvector('simple', a.name) @@ to_tsquery('simple', 'silent & waves')
  AND a.country = 'Україна'
ORDER BY f.event_date DESC
LIMIT 20;

-- Запит 3 (BRIN). Найдорожчі виступи (490-500 тис.): кількість і середній гонорар за сценами
EXPLAIN (ANALYZE, BUFFERS)
SELECT stage_name, COUNT(*) AS performances, ROUND(AVG(fee_amount), 2) AS avg_fee
FROM lineups
WHERE fee_amount BETWEEN 490000 AND 500000
GROUP BY stage_name
ORDER BY avg_fee DESC;

-- Запит 4 (BRIN). 20 хедлайнерів з гонораром від 450 до 455 тис., від найбільшого
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, festival_id, artist_id, stage_name, fee_amount
FROM lineups
WHERE fee_amount BETWEEN 450000 AND 455000
  AND is_headliner
ORDER BY fee_amount DESC
LIMIT 20;

-- Запит 5 (GIN, часте слово). Виконавці зі словом «Golden» за країнами
EXPLAIN (ANALYZE, BUFFERS)
SELECT country, COUNT(*) AS artists_count
FROM artists
WHERE to_tsvector('simple', name) @@ to_tsquery('simple', 'golden')
GROUP BY country;


-- ===== Крок 2. Створення індексів =====

-- GIN: повнотекстовий індекс за виразом to_tsvector(назва виконавця).
-- 'simple' - без мовних правил, кожне слово назви стає окремим ключем індексу.
CREATE INDEX idx_artists_name_gin
    ON artists USING GIN (to_tsvector('simple', name));

-- BRIN: для кожних 16 сторінок таблиці зберігає лише мінімальний і максимальний гонорар.
CREATE INDEX idx_lineups_fee_brin
    ON lineups USING BRIN (fee_amount) WITH (pages_per_range = 16);

ANALYZE artists;
ANALYZE lineups;

-- Розмір індексів порівняно з таблицями
SELECT relname AS name, pg_size_pretty(pg_relation_size(oid)) AS size
FROM pg_class
WHERE relname IN ('artists', 'idx_artists_name_gin', 'lineups', 'idx_lineups_fee_brin');


-- ===== Крок 3. Ті самі запити 1-5 ПІСЛЯ створення індексів =====
-- (виконати ще раз запити 1-5 з кроку 1)
-- Очікування: запити 1, 2, 5 використовують idx_artists_name_gin (Bitmap Index Scan);
-- запити 3 і 4 - ні (Seq Scan), бо гонорари лежать у таблиці впереміш (correlation близько 0).
-- Це і є випадок, коли індекс не дає виграшу.


-- ===== Крок 4. Робимо BRIN корисним: впорядковуємо рядки lineups за гонораром =====
-- CLUSTER фізично переписує таблицю в порядку індексу. Для цього потрібен тимчасовий B-tree,
-- після CLUSTER він більше не потрібен.
CREATE INDEX tmp_lineups_fee_btree ON lineups (fee_amount);
CLUSTER lineups USING tmp_lineups_fee_btree;
DROP INDEX tmp_lineups_fee_btree;
REINDEX INDEX idx_lineups_fee_brin;
ANALYZE lineups;

SELECT attname, correlation
FROM pg_stats
WHERE tablename = 'lineups' AND attname IN ('id', 'fee_amount');

-- Тепер ще раз запити 3 і 4: очікуємо Bitmap Index Scan on idx_lineups_fee_brin
