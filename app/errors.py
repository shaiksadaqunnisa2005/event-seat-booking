from flask import jsonify, render_template, request

from .services.errors import ServiceError


def register_error_handlers(app):
    def _is_api():
        return request.path.startswith("/api/")

    @app.errorhandler(ServiceError)
    def service_error(e):
        body, status = e.to_response()
        return jsonify(body), status

    @app.errorhandler(404)
    def not_found(_e):
        if _is_api():
            return jsonify(error="not_found", message="Resource not found."), 404
        return render_template("error.html", code=404, message="We could not find that page."), 404

    @app.errorhandler(405)
    def method_not_allowed(_e):
        if _is_api():
            return jsonify(error="method_not_allowed"), 405
        return "Method not allowed", 405

    @app.errorhandler(500)
    def server_error(_e):
        from .extensions import db

        db.session.rollback()
        if _is_api():
            return jsonify(error="server_error", message="Something went wrong."), 500
        return "Server error", 500
