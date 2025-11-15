import requests
from bson import ObjectId

from db import db
from utils.api_request import send_api_request


def get_product_list(token: str = None):
    url = 'https://ha.c.skj.fi/api/skj/product'

    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {token}"
    }

    try:
        response = send_api_request(url=url, method='GET', headers=headers)
        return response
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        return e

def get_product_details(token: str, filters: str = None, skip: int = None,
                        top: int = None, orderby: str = None):
    # url = f"https://ha.c.skj.fi/api/skj/productText?$filter=product/id eq '{product_id}'"
    # url = f"https://ha.c.skj.fi/api/skj/productText?$filter=product/id eq '0000036' and title eq 'KUVAUS'"
    # url = f"https://ha.c.skj.fi/api/skj/productText?$filter=product/id eq '99999980'"
    url = f"https://ha.c.skj.fi/api/skj/productText?"

    if filters:
        url += f'%24filter={filters}'
    if skip:
        url += f'&%24skip={skip}'
    if top:
        url += f'&%24top={top}'
    if orderby:
        url += f'&%24orderby={orderby}'

    headers = {
        'accept': 'application/json',
        'Content-Type': 'application/json',
        'Authorization': f"Bearer {token}"
    }

    try:
        response = send_api_request(url=url, method='GET', headers=headers)
        return True, response
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        return False, e


def get_product_details_from_db(count: int = None, merchant_id: str = None, application_id: str = None,
                                product_ids: list = None):
    product_collection = db.get_collection('product')

    query = {}

    if merchant_id:
        query['merchant'] = merchant_id

    if application_id:
        query['application'] = application_id

    if product_ids:
        # query['_id'] = {"$in": [ObjectId(id) for id in product_ids]}
        query['_id'] = {"$in": product_ids}

    if count:
        products = list(product_collection.find(query).limit(count))
    else:
        products = list(product_collection.find(query))

    if not products:
        return False, products
    return True, products