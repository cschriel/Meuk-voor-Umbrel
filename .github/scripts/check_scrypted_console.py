"""Verify the console behind Umbrel's TLS terminator, including its entry script."""
from html.parser import HTMLParser
import sys
from urllib.parse import urljoin, urlsplit
from urllib.request import urlopen


class Console(HTMLParser):
    script = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script" and attrs.get("type") == "module" and attrs.get("src"):
            self.script = attrs["src"]


def check(url):
    with urlopen(url, timeout=5) as response:
        page = response.read().decode()
        console = Console()
        console.feed(page)
        if "Scrypted Management Console" not in page or not console.script:
            raise ValueError("Scrypted console not ready")
        script = urljoin(response.url, console.script)
    if urlsplit(script)[:2] != urlsplit(url)[:2]:
        raise ValueError("Console must load from the same origin")
    with urlopen(script, timeout=5) as response:
        if "javascript" not in response.headers.get_content_type() or not response.read(1):
            raise ValueError("Console script missing")
    print("Scrypted console HTML and JavaScript loaded")


if __name__ == "__main__":
    try:
        check(sys.argv[1])
    except (OSError, ValueError) as error:
        sys.exit(str(error))
