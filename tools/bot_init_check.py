import sys
sys.path.insert(0, '.')

from python_bot.bot import TelegramBotService


def main() -> None:
    svc = TelegramBotService()
    ctx = svc._load_context()  # type: ignore[attr-defined]
    print('Context OK:')
    print('  token set:', bool(ctx.token))
    print('  admins:', ctx.admins)
    print('  proxy_url:', ctx.proxy_url)
    print('  api_base:', ctx.api_base)
    print('  language:', ctx.language)


if __name__ == '__main__':
    main()

