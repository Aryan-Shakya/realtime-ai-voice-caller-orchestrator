import os
import argparse
from twilio.rest import Client
from dotenv import load_dotenv

load_dotenv()

def make_call(ngrok_url: str):
    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    twilio_number = os.getenv("TWILIO_PHONE_NUMBER")
    recipient = os.getenv("RECIPIENT_PHONE_NUMBER")
    
    if not all([account_sid, auth_token, twilio_number, recipient]):
        print("Missing required environment variables in .env")
        return

    client = Client(account_sid, auth_token)

    # Ensure ngrok_url doesn't have a trailing slash
    ngrok_url = ngrok_url.rstrip('/')

    print(f"Calling {recipient} from {twilio_number}...")
    print(f"Webhook URL: {ngrok_url}/twiml")
    
    call = client.calls.create(
        url=f"{ngrok_url}/twiml",
        to=recipient,
        from_=twilio_number,
        method="POST"
    )

    print(f"Call initiated! SID: {call.sid}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trigger an outbound Twilio call.")
    parser.add_argument("--url", required=True, help="Your public ngrok HTTPS URL (e.g., https://xyz.ngrok.app)")
    args = parser.parse_args()
    
    make_call(args.url)
