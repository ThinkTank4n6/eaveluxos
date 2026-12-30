# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""EaveLuxOS on a phone: its own page, shown in the app's window."""
import logging

import toga
from toga.style import Pack

from eaveluxos_mobile import local


def open_outside(url: str):
    """Show another site in the phone's own browser."""
    if toga.platform.current_platform == "android":
        from android.content import Intent
        from android.net import Uri
        toga.App.app._impl.native.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)))
    else:
        from rubicon.objc import ObjCClass
        ObjCClass("UIApplication").sharedApplication.openURL(
            ObjCClass("NSURL").URLWithString(url), options={}, completionHandler=None)


def stay(webview, url, **kwargs) -> bool:
    """The window holds only this app's page: it has no way back from another."""
    if not url.startswith(("http://", "https://")) or url.startswith(f"http://{local.HOST}:"):
        return True
    open_outside(url)
    return False


class EaveLuxOS(toga.App):
    def startup(self):
        logging.basicConfig(level=logging.INFO)
        self.main_window = toga.Window(title=self.formal_name)
        try:
            self.main_window.content = toga.WebView(
                url=local.start(self.paths.data), on_navigation_starting=stay, style=Pack(flex=1))
        except Exception as e:              # say why, in place of closing at once
            logging.exception("EaveLuxOS couldn't start")
            self.main_window.content = toga.Label(f"EaveLuxOS couldn't start: {e}", style=Pack(margin=30))
        self.main_window.show()


def main():
    return EaveLuxOS()
