from flask import jsonify, request
from functools import wraps
import json

jsonp_notice = """
// MediaCrush supports Cross Origin Resource Sharing requests.
// There is no reason to use JSONP; please use CORS instead.
// For more information, see https://mediacru.sh/docs/api"""

def json_output(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        def jsonify_wrap(obj):
            callback = request.args.get('callback', False)
            jsonification = jsonify(obj)
            if callback:
                payload = jsonification.get_data(as_text=True)
                jsonification.set_data("%s(%s);\n%s" % (callback, payload, jsonp_notice))
                jsonification.mimetype = "text/javascript"

            return jsonification

        result = f(*args, **kwargs)
        if isinstance(result, tuple):
            return jsonify_wrap(result[0]), result[1]
        if isinstance(result, dict):
            return jsonify_wrap(result)

        # This is a fully fleshed out  response, return it immediately
        return result

    return wrapper

def cors(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        res = f(*args, **kwargs)
        if request.headers.get('x-cors-status', False):
            if isinstance(res, tuple):
                body = res[0]
                code = res[1]
                if hasattr(body, "get_data"):
                    json_text = body.get_data(as_text=True)
                else:
                    json_text = json.dumps(body)
            else:
                json_text = res.get_data(as_text=True)
                code = 200

            o = json.loads(json_text)
            o['x-status'] = code

            return jsonify(o)

        return res

    return wrapper
