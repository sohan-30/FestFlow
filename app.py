import os

from shared.app_factory import create_base_app
from module_a import module_a_bp

app = create_base_app()
app.register_blueprint(module_a_bp)
# from module_b import module_b_bp
# app.register_blueprint(module_b_bp)
# from module_c import module_c_bp
# app.register_blueprint(module_c_bp)

if __name__ == "__main__":
    app.run(port=5000, debug=os.getenv("FLASK_DEBUG") == "1")
