import os
import requests
from dotenv import load_dotenv

# Load credentials from .env file
load_dotenv()

# Configuration
VAPI_PRIVATE_KEY = os.getenv("VAPI_PRIVATE_KEY")
ASSISTANT_ID = os.getenv("ASSISTANT_ID")
RECIPIENT_PHONE_NUMBER = os.getenv("RECIPIENT_PHONE_NUMBER")

# Optional: If you want to specify Twilio credentials inline
TWILIO_PHONE_NUMBER = os.getenv("TWILIO_PHONE_NUMBER")
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")

def trigger_outbound_call():
    if not VAPI_PRIVATE_KEY:
        print("[ERROR] Please set VAPI_PRIVATE_KEY in your .env file.")
        return
    if not ASSISTANT_ID:
        print("[ERROR] Please set ASSISTANT_ID in your .env file.")
        return
    if not RECIPIENT_PHONE_NUMBER:
        print("[ERROR] Please set RECIPIENT_PHONE_NUMBER in your .env file.")
        return

    print("--- Initiating Outbound Phone Call ---")
    print(f"To: {RECIPIENT_PHONE_NUMBER}")
    print(f"Using Assistant ID: {ASSISTANT_ID}")

    url = "https://api.vapi.ai/call/phone"
    headers = {
        "Authorization": f"Bearer {VAPI_PRIVATE_KEY}",
        "Content-Type": "application/json"
    }

    # If you have linked Twilio in the Vapi Dashboard, you can omit the "phoneNumber" key
    # and Vapi will automatically use your default registered Vapi phone number.
    # If you want to pass Twilio credentials dynamically, you can use the payload below.
    payload = {
        "assistantId": ASSISTANT_ID,
        "customer": {
            "number": RECIPIENT_PHONE_NUMBER
        }
    }

    # Attach Twilio credential overrides if specified
    if TWILIO_PHONE_NUMBER and TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN:
        payload["phoneNumber"] = {
            "twilioPhoneNumber": TWILIO_PHONE_NUMBER,
            "twilioAccountSid": TWILIO_ACCOUNT_SID,
            "twilioAuthToken": TWILIO_AUTH_TOKEN
        }
        print(f"From Twilio Number: {TWILIO_PHONE_NUMBER}")
    else:
        print("Using phone number settings registered in your Vapi Dashboard.")

    try:
        response = requests.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()
        print("\n[SUCCESS] Call triggered successfully!")
        print(f"Call ID: {data.get('id')}")
        print(f"Status: {data.get('status')}")
    except requests.exceptions.HTTPError as e:
        print(f"\n[HTTP ERROR] Failed to place call: {e}")
        try:
            print(f"Details: {response.json()}")
        except Exception:
            print(f"Raw Response: {response.text}")
    except Exception as e:
        print(f"\n[ERROR] An unexpected error occurred: {e}")

if __name__ == "__main__":
    trigger_outbound_call()
