"""
Pluggable SMS gateway abstraction.

Default provider is "console", which simply logs the OTP to the server
console instead of sending a real SMS. This lets the whole app be
developed and tested end-to-end on Termux with zero SMS cost / zero
external API keys. Switch SMS_PROVIDER in .env to go live with a real
gateway (MSG91 / Twilio / AWS SNS / Fast2SMS) in production.
"""
import logging
import requests
from app.config import settings

logger = logging.getLogger("sms_service")


class SMSDeliveryError(Exception):
    pass


def _send_console(mobile_number: str, otp: str) -> None:
    logger.info("=" * 50)
    logger.info(f"[DEV SMS] To: {mobile_number}")
    logger.info(f"[DEV SMS] Your {settings.APP_NAME} OTP is {otp}")
    logger.info("=" * 50)




def _send_termux(mobile_number: str, otp: str) -> None:
    resp = requests.post(
        "http://127.0.0.1:5001/send-sms",
        json={
            "secret": "rtk_secret_123",
            "number": mobile_number,
            "message": f"Your {settings.APP_NAME} OTP is {otp}",
        },
        timeout=10,
    )

    if resp.status_code != 200:
        raise SMSDeliveryError(resp.text)


def _send_msg91(mobile_number: str, otp: str) -> None:
    url = "https://control.msg91.com/api/v5/otp"
    payload = {
        "template_id": settings.MSG91_TEMPLATE_ID,
        "mobile": mobile_number.lstrip("+"),
        "authkey": settings.MSG91_AUTH_KEY,
        "otp": otp,
        "sender": settings.MSG91_SENDER_ID,
    }
    resp = requests.post(url, json=payload, timeout=10)
    if resp.status_code >= 400:
        raise SMSDeliveryError(f"MSG91 error: {resp.text}")


def _send_twilio(mobile_number: str, otp: str) -> None:
    from twilio.rest import Client  # imported lazily so it's not a hard dependency

    client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    client.messages.create(
        body=f"Your {settings.APP_NAME} OTP is {otp}",
        from_=settings.TWILIO_FROM_NUMBER,
        to=mobile_number,
    )


def _send_aws_sns(mobile_number: str, otp: str) -> None:
    import boto3  # imported lazily

    sns = boto3.client(
        "sns",
        region_name=settings.AWS_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    )
    sns.publish(PhoneNumber=mobile_number, Message=f"Your {settings.APP_NAME} OTP is {otp}")


def _send_fast2sms(mobile_number: str, otp: str) -> None:
    url = "https://www.fast2sms.com/dev/bulkV2"
    headers = {"authorization": settings.FAST2SMS_API_KEY}
    payload = {
        "route": "otp",
        "variables_values": otp,
        "numbers": mobile_number.lstrip("+").lstrip("91"),
    }
    resp = requests.post(url, data=payload, headers=headers, timeout=10)
    if resp.status_code >= 400:
        raise SMSDeliveryError(f"Fast2SMS error: {resp.text}")


_PROVIDERS = {
    "console": _send_console,
    "termux": _send_termux,
    "msg91": _send_msg91,
    "twilio": _send_twilio,
    "aws_sns": _send_aws_sns,
    "fast2sms": _send_fast2sms,
}


def send_otp_sms(mobile_number: str, otp: str) -> None:
    provider = _PROVIDERS.get(settings.SMS_PROVIDER, _send_console)
    try:
        provider(mobile_number, otp)
    except Exception as exc:
        logger.error(f"SMS send failed: {exc}")
        raise SMSDeliveryError(str(exc))
