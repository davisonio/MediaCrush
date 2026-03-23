from functools import wraps


HTTP_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


def route(rule, **options):
    def decorator(func):
        routes = getattr(func, "_mc_routes", [])
        routes.append((rule, options))
        func._mc_routes = routes
        return func

    return decorator


class FlaskView:
    route_base = None

    @classmethod
    def _default_route_base(cls):
        name = cls.__name__
        if name.endswith("View"):
            name = name[:-4]
        return "/" + name.lower()

    @classmethod
    def register(cls, app):
        view = cls()
        route_base = cls.route_base or cls._default_route_base()
        route_base = route_base.rstrip("/") or "/"
        class_decorators = list(getattr(cls, "decorators", []))

        for name in dir(cls):
            if name.startswith("_"):
                continue

            func = getattr(cls, name)
            if not callable(func):
                continue

            bound = getattr(view, name)
            for decorator in class_decorators:
                bound = decorator(bound)
            routes = list(getattr(func, "_mc_routes", []))

            if routes:
                for index, (rule, options) in enumerate(routes):
                    methods = options.get("methods")
                    if methods is None:
                        methods = ["GET"]
                    endpoint = f"{cls.__name__}.{name}.{index}"
                    app.add_url_rule(rule, endpoint, bound, **{**options, "methods": methods})
                continue

            if name == "index":
                app.add_url_rule(f"{route_base}/", f"{cls.__name__}.index", bound, methods=["GET"])
            elif name == "get":
                app.add_url_rule(f"{route_base}/<doc>", f"{cls.__name__}.get", bound, methods=["GET"])
            elif name == "post":
                app.add_url_rule(f"{route_base}/", f"{cls.__name__}.post", bound, methods=["POST"])
