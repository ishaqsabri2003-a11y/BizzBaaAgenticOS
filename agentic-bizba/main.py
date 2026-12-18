"""BizBaa OS - Your Computer. Your Commands. Your AI Agent."""
from __future__ import annotations

import logging
import re
import sys


class RedactingFilter(logging.Filter):
    """Keeps API keys out of the log file."""
    _KEY = re.compile(r"gsk_[A-Za-z0-9]{10,}|(GROQ_API_KEY\s*[=:]\s*)\S+", re.I)

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = self._KEY.sub(lambda m: (m.group(1) or "") + "[REDACTED]", str(record.getMessage()))
        record.args = ()
        return True


def setup_logging() -> None:
    from config.settings import APP_DIR, LOG_FILE
    APP_DIR.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
    handler.addFilter(RedactingFilter())
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logging.basicConfig(level=logging.INFO, handlers=[handler])


def main() -> int:
    if sys.version_info < (3, 10):
        print("BizBaa OS needs Python 3.10+ (3.12+ recommended).")
        return 1
    setup_logging()
    from bootstrap import build_services
    from gui.dashboard import Dashboard
    app = Dashboard(build_services())
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
