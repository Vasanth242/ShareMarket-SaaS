"""Best-effort Telegram notifications; notification failures never crash trading."""
import logging
import requests

class Telegram:
    def __init__(self,cfg):
        self.enabled=bool(cfg.get("enabled"))
        self.token=cfg.get("bot_token","")
        self.chat_id=cfg.get("chat_id","")
        self.session=requests.Session()

    def send(self,message):
        message=str(message)
        if not self.enabled:
            print("\n[TELEGRAM DISABLED]\n"+message)
            return False
        if not self.token or not self.chat_id:
            logging.error("Telegram enabled but bot token/chat ID is missing")
            return False
        url=f"https://api.telegram.org/bot{self.token}/sendMessage"
        chunks=[message[i:i+4000] for i in range(0,len(message),4000)] or [""]
        ok=True
        for chunk in chunks:
            try:
                response=self.session.post(url,data={"chat_id":self.chat_id,"text":chunk},timeout=8)
                response.raise_for_status()
                payload=response.json()
                if not payload.get("ok"):
                    logging.error("Telegram API rejected message: %s",payload.get("description","unknown error"))
                    ok=False
            except Exception as exc:
                # Do not log request URL: it contains the bot token.
                logging.error("Telegram send failed (%s): %s",type(exc).__name__,str(exc).split("bot")[0])
                ok=False
        return ok
