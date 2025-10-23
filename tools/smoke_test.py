import sys
sys.path.insert(0, '.')

from python_bot.database import init_engine
from python_bot.services.settings import SettingService
from python_bot.services.inbound import InboundService


def main() -> None:
    print('Init engine...')
    engine = init_engine()
    # SQLAlchemy 2.0: inspect for table names
    try:
        from sqlalchemy import inspect
        insp = inspect(engine)
        tables = insp.get_table_names()
    except Exception:
        tables = []
    print('Tables:', tables)

    s = SettingService()
    print('Token:', s.GetTgBotToken())
    print('ChatId:', s.GetTgBotChatId())

    ib = InboundService()
    print('Usage by tg (0):', ib.GetClientTrafficTgBot(0))
    print('Usage by email (example):', ib.GetClientTrafficByEmail('example@example.com'))


if __name__ == '__main__':
    main()

