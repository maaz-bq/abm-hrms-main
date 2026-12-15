# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

from . import models
from . import friend_service_order_api
from . import service
from . import controllers

# Register Friend JSON-RPC methods when the module is loaded.
from .service import common  # noqa: F401
