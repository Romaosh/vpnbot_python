from pathlib import Path


def main():
    p = Path('python_bot/bot.py')
    s = p.read_text(encoding='utf-8')
    lines = s.splitlines()
    new_lines = []
    for line in lines:
        if 'Network:' in line and 'net_io_up' in line and 'net_io_down' in line:
            new_lines.append('            f"Network: Up {self._format_bytes(status.net_io_up)}/s, Down {self._format_bytes(status.net_io_down)}/s",')
        else:
            new_lines.append(line)
    p.write_text("\n".join(new_lines), encoding='utf-8')
    print('Patched python_bot/bot.py network line')


if __name__ == '__main__':
    main()

