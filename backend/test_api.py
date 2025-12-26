import requests
import json

# URL of the running backend
url = "http://localhost:8005/searchGpt/stream_langgraph"

# Request payload
payload = {
    "EntryId": "0",
    "system_message": "",
    "query": "How many Paid Leaves i get",
    "user_products": "",
    "context": "",
    "SearchInDocument": 63,
    "top_k": 5,
    "is_user_module_include": False,
    "filterId": 0,
    "AgentId": 0,
    "user_id": 0,
    "document_ids": None
}

# Headers
headers = {
    "Content-Type": "application/json",
    # Add Authorization if needed: "Authorization": "Bearer YOUR_TOKEN"
}

# Make the POST request
response = requests.post(url, json=payload, headers=headers, stream=True)

# Print the status code
print(f"Status Code: {response.status_code}")

# Since it's streaming, read the response line by line
for line in response.iter_lines():
    if line:
        decoded_line = line.decode('utf-8')
        print(decoded_line)
