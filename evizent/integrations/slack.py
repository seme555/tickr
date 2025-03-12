import requests
import json
import logging
# URL to tellitix #warnings channel
slack_webhook_url = "https://hooks.slack.com/services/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"

def send_slack_alert(webhook_url, message):
    """
    Send critical alert message to Slack
    """
    slack_data = {'text': message}
    
    response = requests.post(
        webhook_url,
        data=json.dumps(slack_data),
        headers={'Content-Type': 'application/json'}
    )
    
    if response.status_code != 200:
        # Log the error if the message couldn't be sent
        logging.error(f"Request to Slack returned an error: {response.status_code}, {response.text}")
        return False
    return True

