from werkzeug.middleware.dispatcher import DispatcherMiddleware

from app import create_app
from CheckIn_SindCON.app import app as checkin_app


erp_app = create_app()

# Public URLs:
#   /                    SindCON ERP
#   /CheckIn_SindCON     CheckIn facial e controle de ponto
app = DispatcherMiddleware(
    erp_app,
    {
        "/CheckIn_SindCON": checkin_app,
    },
)
