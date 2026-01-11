import requests

debug = True

def get_user_app_token(auth_token):
    url38 = "https://api.puter.com/auth/get-user-app-token"
    headers38 = {
        "host": "api.puter.com",
        "connection": "keep-alive",
        "authorization": f"Bearer {auth_token}",
        "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36",
        "accept": "*/*",
        "origin": "https://puter.com",
        "sec-fetch-site": "same-site",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "referer": "https://puter.com/",
        "accept-encoding": "gzip",
        "accept-language": "en-US,en;q=0.9",
        "content-type": "application/json"
    }
    body_auth = {
        "origin": "http://localhost:5500"
    }
    response38 = requests.post(url38, headers=headers38, json=body_auth)
    if debug:
        print(response38.status_code)
        print(response38.headers)
        print(response38.text)
    
    # Extracting the new token from the response38 text
    new_token = response38.json().get("token")
    print("Extracted new token:", new_token)
    return new_token


if __name__ == "__main__":
    auth_token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0IjoiYXUiLCJ2IjoiMC4wLjAiLCJ1dSI6IlJLZzFyNmRtUjd5ZEVLbC9jek9sc1E9PSIsImF1IjoiaWRnL2ZEMDdVTkdhSk5sNXpXUGZhUT09IiwicyI6IkZwVFFJZFB1VWE5VDlGWEROKzVjNWc9PSIsImlhdCI6MTc1OTk0MjgyMH0.8nyoL5QSpo4TQ0rHgw2DfYL98K8OnaauWcOxL8IItXY"
    get_user_app_token(auth_token)