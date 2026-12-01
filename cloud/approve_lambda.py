"""The cloud binding of the approval function: a thin wrapper, kept apart from the logic in approve_handler.py.

NOT RUN IN A REAL ACCOUNT. It follows the shape of the provider's function-URL request and its object-store client as
the author knows them; check the event fields, the response shape and the client calls on first use.

The function's role may only write records and read page.json, so this store cannot list or read records: it writes
one file per press, and the machine's reader counts two records for the same decision once.
"""

import base64
import json
import os

import approve_handler

PAGE_KEY = 'page.json'


class ObjectStore:
    """The record store as a bucket: write only."""

    def __init__(self, client, bucket):
        self.client, self.bucket = client, bucket

    def names(self):
        return []

    def get(self, name):
        raise KeyError(name)

    def put(self, name, text):
        self.client.put_object(Bucket=self.bucket, Key=name, Body=text.encode())
        return True


def read_page(client, bucket):
    """(parsed page.json, '') or (None, why). An unreadable page refuses every request, with the reason: the kind of
    error is logged and named in the answer, never the page or the request."""
    try:
        return json.loads(client.get_object(Bucket=bucket, Key=PAGE_KEY)['Body'].read()), ''
    except Exception as e:  # noqa: BLE001 - whatever it was, nothing may be recorded
        print('approve_lambda: %s could not be read: %s' % (PAGE_KEY, type(e).__name__))
        return None, type(e).__name__


def make_signer(kms, key_id):
    """The signature of the owner's approvals: made by the cloud key service with a key that never leaves it, over the
    text `approve_handler.signed_text` builds, as RSA PKCS#1 v1.5 with SHA-256 (what `openssl dgst -sha256 -verify`
    checks). The function's role may use this one key to sign and nothing else; the machine holds only the public
    half."""

    def sign(message):
        out = kms.sign(KeyId=key_id, Message=message, MessageType='RAW', SigningAlgorithm='RSASSA_PKCS1_V1_5_SHA_256')
        return base64.b64encode(out['Signature']).decode()

    return sign


def respond(event, client, records_bucket, page_bucket, sign=None):
    page, why = read_page(client, page_bucket)
    if page is None:
        text = 'The page data could not be read (%s), so nothing was recorded.' % why
        return {'statusCode': 503, 'headers': {'content-type': 'text/plain'}, 'body': text}
    body = event.get('body') or ''
    if event.get('isBase64Encoded'):
        body = base64.b64decode(body).decode('utf-8', 'replace')
    status, text = approve_handler.handle_http(
        event.get('headers') or {}, body, ObjectStore(client, records_bucket), page, sign=sign
    )
    return {'statusCode': status, 'headers': {'content-type': 'text/plain'}, 'body': text}


def lambda_handler(event, context):
    import boto3  # in the function runtime; imported here so the logic above runs without it

    sign = make_signer(boto3.client('kms'), os.environ['APPROVAL_KEY_ID'])
    return respond(event, boto3.client('s3'), os.environ['RECORDS_BUCKET'], os.environ['PAGE_BUCKET'], sign=sign)
