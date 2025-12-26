import json
import requests
from typing import List, Optional

class Attachment:
    def __init__(self, content: str = None, mime_type: str = None, name: str = None, file_cache_key: str = None):
        self.content = content
        self.mime_type = mime_type
        self.name = name
        self.file_cache_key = file_cache_key

class Bcc:
    def __init__(self, email_address: 'EmailAddress' = None):
        self.email_address = email_address

class Cc:
    def __init__(self, email_address: 'EmailAddress' = None):
        self.email_address = email_address

class EmailAddress:
    def __init__(self, address: str = None, name: str = None):
        self.address = address
        self.name = name

class From:
    def __init__(self, address: str = None, name: str = None):
        self.address = address
        self.name = name

class InlineImage:
    def __init__(self, mime_type: str = None, content: str = None, cid: str = None, file_cache_key: str = None):
        self.mime_type = mime_type
        self.content = content
        self.cid = cid
        self.file_cache_key = file_cache_key

class MimeHeaders:
    def __init__(self, XZylkerUser: str = None):
        self.XZylkerUser = XZylkerUser

class ReplyTo:
    def __init__(self, address: str = None, name: str = None):
        self.address = address
        self.name = name

class ZeptoEmailMessage:
    def __init__(self, bounce_address: str = None, from_: From = None, to: List['To'] = None, subject: str = None,
                 textbody: str = None, htmlbody: str = None, cc: List[Cc] = None, attachments: List[Attachment] = None):
        self.bounce_address = bounce_address
        self.from_ = from_
        self.to = to or []
        self.subject = subject
        self.textbody = textbody
        self.htmlbody = htmlbody
        self.cc = cc or []
        self.attachments = attachments or []

class To:
    def __init__(self, email_address: EmailAddress = None):
        self.email_address = email_address

class Datum:
    def __init__(self, code: str = None, additional_info: List[object] = None, message: str = None):
        self.code = code
        self.additional_info = additional_info or []
        self.message = message

class EmailResponse:
    def __init__(self, data: List[Datum] = None, message: str = None, request_id: str = None, object_: str = None):
        self.data = data or []
        self.message = message
        self.request_id = request_id
        self.object_ = object_

class ZeptoEmail:
    AUTHORIZATION_KEY = "Zoho-enczapikey PHtE6r0FQL+9g2Z58kNRsPPpEpShZo97qOtufgNPsopEDPRXH01W+ostwDe3rxx/BKRHEfTPyotq4rzPtL6AI2vpYT1JDmqyqK3sx/VYSPOZsbq6x00csl8TcEXfVY7pc9Nt3STRstbcNA=="
    FROM_EMAIL = "noreply@antraweb.com"
    FROM_NAME = "noreply@antraweb.com"
    BOUNCE_ADDRESS = "undelivered@bounce.antraweb.com"

    @staticmethod
    def send(subject: str, message: str, to_list: List[str], attachments: List[Attachment] = None) -> bool:
        print(f"ZeptoEmail.send called with subject: {subject}, to: {to_list}")
        success = False

        base_address = "https://api.zeptomail.in/v1.1/email"

        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/json',
            'Authorization': ZeptoEmail.AUTHORIZATION_KEY
        }

        email_message = ZeptoEmailMessage()
        email_message.subject = subject
        email_message.from_ = From(address=ZeptoEmail.FROM_EMAIL, name=ZeptoEmail.FROM_NAME)
        email_message.htmlbody = message
        email_message.bounce_address = ZeptoEmail.BOUNCE_ADDRESS
        email_message.to = [To(email_address=EmailAddress(address=to, name=to.split('@')[0])) for to in to_list]

        if attachments:
            email_message.attachments = [Attachment(content=att.content, mime_type="application/octet-stream", name=att.name) for att in attachments]

        data = {
            'bounce_address': email_message.bounce_address,
            'from': {'address': email_message.from_.address, 'name': email_message.from_.name},
            'to': [{'email_address': {'address': t.email_address.address, 'name': t.email_address.name}} for t in email_message.to],
            'subject': email_message.subject,
            'htmlbody': email_message.htmlbody,
            'attachments': [{'content': a.content, 'mime_type': a.mime_type, 'name': a.name} for a in email_message.attachments] if email_message.attachments else []
        }

        response = requests.post(base_address, headers=headers, json=data)
        print(f"ZeptoMail API response status: {response.status_code}")
        print(f"ZeptoMail API response text: {response.text}")

        if response.status_code in [200, 201]:
            email_response = response.json()
            print(f"ZeptoMail API response JSON: {email_response}")
            if email_response.get('message', '').upper() == 'OK':
                success = True

        return success

    @staticmethod
    def send_with_cc(subject: str, message: str, to_list: List[str], cc_list: List[str]) -> EmailResponse:
        to_list = list(set(to_list))
        cc_list = list(set(cc_list))

        base_address = "https://api.zeptomail.in/v1.1/email"

        headers = {
            'Accept': 'application/json',
            'Content-Type': 'application/json',
            'Authorization': ZeptoEmail.AUTHORIZATION_KEY
        }

        email_message = ZeptoEmailMessage()
        email_message.subject = subject
        email_message.from_ = From(address=ZeptoEmail.FROM_EMAIL, name=ZeptoEmail.FROM_NAME)
        email_message.htmlbody = message
        email_message.bounce_address = ZeptoEmail.BOUNCE_ADDRESS
        email_message.to = [To(email_address=EmailAddress(address=to, name=to.split('@')[0])) for to in to_list]
        email_message.cc = [Cc(email_address=EmailAddress(address=cc, name=cc.split('@')[0])) for cc in cc_list]

        data = {
            'bounce_address': email_message.bounce_address,
            'from': {'address': email_message.from_.address, 'name': email_message.from_.name},
            'to': [{'email_address': {'address': t.email_address.address, 'name': t.email_address.name}} for t in email_message.to],
            'cc': [{'email_address': {'address': c.email_address.address, 'name': c.email_address.name}} for c in email_message.cc],
            'subject': email_message.subject,
            'htmlbody': email_message.htmlbody
        }

        response = requests.post(base_address, headers=headers, json=data)

        email_response = EmailResponse()
        if response.status_code in [200, 201]:
            resp_json = response.json()
            email_response.message = resp_json.get('message')
            email_response.request_id = resp_json.get('request_id')
            email_response.object_ = resp_json.get('object')
            email_response.data = [Datum(code=d.get('code'), additional_info=d.get('additional_info', []), message=d.get('message')) for d in resp_json.get('data', [])]

        return email_response
