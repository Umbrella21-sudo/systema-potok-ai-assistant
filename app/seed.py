from datetime import datetime, timedelta, timezone

from app.database import connection, initialize_database


def seed_database() -> None:
    initialize_database()
    with connection() as db:
        if db.execute("SELECT COUNT(*) FROM clients").fetchone()[0]:
            return
        clients = [
            ("ООО Альфа", "Ритейл", "pilot", "Анна Смирнова", "Директор по клиентскому сервису", "anna.smirnova@alpha.example", "Внедрение AI-анализа звонков для контроля качества."),
            ("АО Вектор", "Финтех", "discovery", "Илья Морозов", "Руководитель поддержки", "ilya.morozov@vector.example", "AI-помощник первой линии поддержки клиентов."),
            ("ООО Орион", "Производство", "implementation", "Мария Белова", "ИТ-директор", "maria.belova@orion.example", "Интеграция AI с CRM и 1С."),
        ]
        db.executemany("INSERT INTO clients(name,industry,status,contact_name,contact_role,contact_email,description) VALUES(?,?,?,?,?,?,?)", clients)
        now = datetime.now(timezone.utc)
        notes = [
            (1, "Согласовали пилот: 30 звонков, критерий успеха — 85% точности классификации. Альфа ждёт план запуска.", now - timedelta(days=6), "Елена, PM"),
            (1, "Обещали прислать коммерческое предложение и матрицу ролей до следующей встречи.", now - timedelta(days=3), "Елена, PM"),
            (2, "Вектор хочет начать с FAQ и эскалации сложных обращений оператору.", now - timedelta(days=4), "Дмитрий, PM"),
            (3, "Орион подтвердил доступ к тестовому контуру 1С после согласования NDA.", now - timedelta(days=2), "Елена, PM"),
        ]
        db.executemany("INSERT INTO notes(client_id,text,created_at,author) VALUES(?,?,?,?)", [(a,b,c.isoformat(),d) for a,b,c,d in notes])
        meetings = [
            (1, "Старт пилота", "Согласовали пилот на 30 звонках и критерий успеха 85%.", "Подготовить план запуска и матрицу ролей.", "Не утверждена методика оценки точности.", "Отправить коммерческое предложение.", (now.date() - timedelta(days=3)).isoformat(), now.isoformat(), "Елена, PM"),
            (2, "Discovery-сессия", "Определили стартовый сценарий: FAQ и эскалации.", "Вектор передаёт 20 FAQ.", "Нет согласованного SLA эскалаций.", "Провести разбор FAQ.", (now.date() - timedelta(days=4)).isoformat(), now.isoformat(), "Дмитрий, PM"),
            (3, "Техническая синхронизация", "Подтвердили тестовый контур 1С после NDA.", "Орион согласует NDA.", "Доступ к данным зависит от NDA.", "Получить согласованный NDA.", (now.date() - timedelta(days=2)).isoformat(), now.isoformat(), "Елена, PM"),
        ]
        db.executemany("INSERT INTO meetings(client_id,title,summary,agreements,risks,next_steps,occurred_at,created_at,author) VALUES(?,?,?,?,?,?,?,?,?)", meetings)
        tasks = [
            (1, "Подготовить план пилота", "Согласовать этапы и владельцев", "open", (now.date()+timedelta(days=2)).isoformat(), now.isoformat()),
            (1, "Отправить коммерческое предложение", "Версия для пилота на 30 звонках", "in_progress", (now.date()+timedelta(days=4)).isoformat(), now.isoformat()),
            (2, "Собрать 20 FAQ", "Материалы для discovery-сессии", "open", (now.date()+timedelta(days=3)).isoformat(), now.isoformat()),
            (3, "Согласовать NDA", "До выдачи доступа к 1С", "open", (now.date()+timedelta(days=1)).isoformat(), now.isoformat()),
        ]
        db.executemany("INSERT INTO tasks(client_id,title,description,status,due_date,created_at) VALUES(?,?,?,?,?,?)", tasks)
