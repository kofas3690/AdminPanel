"""7.9.94: the weekly report on the phone (contract section 55): read it, and for administrators on a full phone (capability
`weekly_report_manage`) switch it on, choose the day and hour, and send it now, as on the web's Alerts page (7.9.93).

  GET  /api/mobile/v1/weeklyreport         {enabled, day, hour, days, channels, last, subject, text}   any phone that may view
  PUT  /api/mobile/v1/weeklyreport         {enabled, day, hour} -> the same                            Idempotency-Key
  POST /api/mobile/v1/weeklyreport/send    {} -> {sent_to, last}                                       Idempotency-Key

`text` is what the report would say now. Recorded in the audit log as on the web (weekly_report_settings,
weekly_report_sent), with the phone."""
from fastapi import Depends, HTTPException, Request
from pydantic import BaseModel, Field
import weeklyreport as W
from audit import audit
from auth import current_user
from mobileapi import router, reply, require, idempotent


def view():
    subject, text = W.compose()
    return {**W.view(), "subject": subject, "text": text}


@router.get("/weeklyreport")
def get_report(request: Request, user: str = Depends(current_user)):
    require(request, user, "view")
    return reply(request, view())


class Settings(BaseModel):
    enabled: bool
    day: int = Field(ge=0, le=6)
    hour: int = Field(ge=0, le=23)
    parts: list[str] | None = Field(None, max_length=len(W.PARTS))    # 7.9.96: None keeps the chosen parts


@router.put("/weeklyreport")
def put_report(body: Settings, request: Request, user: str = Depends(current_user)):
    require(request, user, "weekly_report_manage")
    ph = getattr(request.state, "phone", None) or {}

    d = W.settle(body)

    def make():
        W.store["cfg"] = d
        audit(user, request.client.host, "weekly_report_settings", phone=ph.get("id", ""), enabled=d["enabled"], day=d["day"], hour=d["hour"],
              parts=",".join(d["parts"]))
        return 200, view()
    return idempotent(request, user, "weekly_report_settings", body.model_dump(), make)


@router.post("/weeklyreport/send")
def send_report(request: Request, user: str = Depends(current_user)):
    require(request, user, "weekly_report_manage")

    def make():
        if not W.channels():
            raise HTTPException(400, "No alert channel is switched on yet. Set up email, Telegram, WhatsApp or ntfy on the web panel's Alerts page first.")
        done = W.send(user, request.client.host)
        if not done:
            raise HTTPException(400, "Sending failed on every channel. See the audit log for the reason.")
        return 200, {"sent_to": done, "last": W.store.get("last")}
    return idempotent(request, user, "weekly_report_send", {}, make)
