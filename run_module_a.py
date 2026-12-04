import os

from shared.app_factory import create_base_app
from module_a import module_a_bp

app = create_base_app()
app.register_blueprint(module_a_bp)

if __name__ == "__main__":
    app.run(port=5001, debug=os.getenv("FLASK_DEBUG") == "1")
