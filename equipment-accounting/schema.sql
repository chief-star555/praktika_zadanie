-- ============================================================
-- Схема базы данных «Учёт оборудования и рабочих мест»
-- SQLite. Связи: Primary Key / Foreign Key
-- ============================================================

PRAGMA foreign_keys = ON;

-- Отделы
CREATE TABLE IF NOT EXISTS departments (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL UNIQUE
);

-- Сотрудники. department_id -> departments.id
CREATE TABLE IF NOT EXISTS employees (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     VARCHAR(150) NOT NULL,
    position      VARCHAR(100) NOT NULL,
    department_id INTEGER NOT NULL REFERENCES departments(id)
);

-- Оборудование. employee_id -> employees.id (NULL = на складе)
CREATE TABLE IF NOT EXISTS equipment (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    inventory_number VARCHAR(50)  NOT NULL UNIQUE,
    title            VARCHAR(150) NOT NULL,
    category         VARCHAR(50)  NOT NULL,
    status           VARCHAR(50)  NOT NULL,
    employee_id      INTEGER REFERENCES employees(id)
);

-- ============================================================
-- Тестовые данные (seed)
-- ============================================================

INSERT OR IGNORE INTO departments (id, name) VALUES
    (1, 'ИТ'),
    (2, 'Бухгалтерия'),
    (3, 'Отдел кадров'),
    (4, 'Продажи'),
    (5, 'Администрация');

INSERT OR IGNORE INTO employees (id, full_name, position, department_id) VALUES
    (1,  'Иванов Иван Петрович',        'Системный администратор',        1),
    (2,  'Смирнова Анна Сергеевна',     'Программист',                    1),
    (3,  'Козлов Дмитрий Алексеевич',   'Бухгалтер',                      2),
    (4,  'Лебедева Ольга Викторовна',   'Главный бухгалтер',              2),
    (5,  'Морозов Сергей Николаевич',   'Специалист по кадрам',            3),
    (6,  'Новикова Елена Павловна',     'Менеджер по продажам',           4),
    (7,  'Фёдоров Артём Владимирович',  'Менеджер по продажам',           4),
    (8,  'Васильева Мария Дмитриевна',  'Секретарь',                      5),
    (9,  'Григорьев Павел Андреевич',   'Инженер технической поддержки',  1),
    (10, 'Захарова Наталья Игоревна',   'Специалист по кадрам',            3);

INSERT OR IGNORE INTO equipment (id, inventory_number, title, category, status, employee_id) VALUES
    (1,  'INV-2024-001', 'Ноутбук Lenovo ThinkPad T14',      'Ноутбук',   'В работе',   2),
    (2,  'INV-2024-002', 'Монитор Dell P2422H',             'Монитор',   'В работе',   1),
    (3,  'INV-2024-003', 'ПК HP ProDesk 400 G7',            'ПК',        'В работе',   3),
    (4,  'INV-2024-004', 'Ноутбук HP EliteBook 840',        'Ноутбук',   'В ремонте',  6),
    (5,  'INV-2024-005', 'Принтер HP LaserJet Pro M404dn',  'Принтер',   'В работе',   4),
    (6,  'INV-2024-006', 'Монитор Samsung Odyssey G3',      'Монитор',   'На складе',  NULL),
    (7,  'INV-2024-007', 'Клавиатура Logitech K120',        'Периферия', 'В работе',   5),
    (8,  'INV-2024-008', 'Мышь Logitech M185',              'Периферия', 'В работе',   7),
    (9,  'INV-2024-009', 'ПК Dell OptiPlex 3080',           'ПК',        'На складе',  NULL),
    (10, 'INV-2024-010', 'Ноутбук ASUS VivoBook 15',        'Ноутбук',   'В работе',   9),
    (11, 'INV-2024-011', 'Сканер Canon LiDE 400',           'Периферия', 'В ремонте',  8),
    (12, 'INV-2024-012', 'Монитор LG UltraGear 24GN65R',    'Монитор',   'В работе',   10),
    (13, 'INV-2024-013', 'ПК Lenovo ThinkCentre M720s',     'ПК',        'В работе',   2),
    (14, 'INV-2024-014', 'Принтер Epson EcoTank L3250',     'Принтер',   'На складе',  NULL),
    (15, 'INV-2024-015', 'Веб-камера Logitech C920',        'Периферия', 'В работе',   1);
