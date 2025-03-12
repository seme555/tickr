assert False, "This is no longer used as we are simply using zyte"

from contextlib import contextmanager

from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service

from evizent.env import logger

from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.core.os_manager import ChromeType
from undetected_chromedriver import Chrome, ChromeOptions


def get_cookies_from_url(url: str):
    return get_cookies_from_url_with_selenium(url)


def get_cookies_from_url_with_playwright(url: str):
    from patchright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch_persistent_context(
            user_data_dir=".playwright",
            channel="chrome",
            headless=False,
            no_viewport=True,
            proxy={
                "server": "198.14.17.107:61234",
                "username": "events363",
                "password": "1l2zX6E3",
            },
        )
        page = browser.new_page()
        page.goto(url)
        cookie_list = page.context.cookies()
        browser.close()

    # Convert list of cookie dictionaries to single dictionary format
    cookies = {c["name"]: c["value"] for c in cookie_list}
    return cookies


def get_cookies_from_url_with_selenium(url: str):
    with headless_browser() as driver:
        # Ensure all cookies deleted
        driver.delete_all_cookies()

        # Goto the url
        driver.get(url)

        # Wait for the page to load
        driver.wait_for_page_load()

        # Get cookies
        cookie_list = driver.get_cookies()

        # Convert list of cookie dictionaries to single dictionary format
        cookies = {c["name"]: c["value"] for c in cookie_list}
        return cookies


@contextmanager
def headless_browser():
    manager = ChromeDriverManager(chrome_type=ChromeType.CHROMIUM, driver_version="85")
    manager.install()

    binary = ChromeDriverManager().install()
    opts = chrome_options(headless=True)
    driver = UnChrome(opts)
    driver._configure_headless()
    return driver


class UnChrome(Chrome):
    def __init__(self, options: ChromeOptions):
        options._session = self
        super(Chrome, self).__init__(options=options, keep_alive=False)

    def start(self):
        # Code to start the browser instance
        logger.debug("browser starting")
        self.get("about:blank")  # Open a blank page to initialize the browser

    def stop(self):
        # Code to stop the browser instance
        logger.debug("browser stopping")
        self.quit()  # Close the browser and clean up resources

    def wait_for_page_load(self):
        wait = WebDriverWait(self, 20)
        wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))


def chrome_options(vnc=False, headless=False):
    ua = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"
    options = ChromeOptions()

    if headless:
        if vnc:
            raise ValueError(
                "chrome_options() cannot specify both vnc=True and headless=True"
            )
        options.headless = True
        options.add_argument("--headless=new")

    options.add_argument(f"--user-agent={ua}")
    options.add_argument("--window-size=1024,1620")
    options.add_argument("--start-maximized")
    # options.add_argument("--zxcvzxcv")
    # options.add_argument("--disable-blink-features")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    # options.add_argument("--remote-debugging-pipe")
    options.add_argument("--disable-gpu")
    options.set_capability(
        "goog:loggingPrefs", {"performance": "ALL", "browser": "ALL"}
    )
    options.set_capability(
        "selenoid:options",
        {
            "browserName": "vnc_uc_chrome" if vnc else "headless_uc_chrome",
            "browserVersion": "latest",
            "platform": "ANY",
            "enableVideo": False,
            "screenResolution": "1024x1620x24",
            "enableVNC": True if vnc else False,
            "enableLog": True,
            "sessionTimeout": "1m",
        },
    )
    options.add_argument("--ignore-ssl-errors=yes")
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--allow-insecure-localhost")
    # options.add_argument(f"--load-extension=./proxy_manager/extension/proxy_folder")

    return options
