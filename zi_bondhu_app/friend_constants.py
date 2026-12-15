# Copyright 2026 Binary Quest Limited
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.html).

# Signup payload values (API still accepts friend_type / type).
FRIEND_TYPE_TECHNICIAN = "technician"
FRIEND_TYPE_PLUMBER = "plumber"
FRIEND_TYPES = (FRIEND_TYPE_TECHNICIAN, FRIEND_TYPE_PLUMBER)

FRIEND_BKASH_ACCOUNT_TYPE_PERSONAL = "personal"
FRIEND_BKASH_ACCOUNT_TYPE_MERCHANT = "merchant"
FRIEND_BKASH_ACCOUNT_TYPE_AGENT = "agent"
FRIEND_BKASH_ACCOUNT_TYPES = (
    FRIEND_BKASH_ACCOUNT_TYPE_PERSONAL,
    FRIEND_BKASH_ACCOUNT_TYPE_MERCHANT,
    FRIEND_BKASH_ACCOUNT_TYPE_AGENT,
)
FRIEND_BKASH_ACCOUNT_TYPE_SELECTION = [
    (FRIEND_BKASH_ACCOUNT_TYPE_PERSONAL, "Personal"),
    (FRIEND_BKASH_ACCOUNT_TYPE_MERCHANT, "Merchant"),
    (FRIEND_BKASH_ACCOUNT_TYPE_AGENT, "Agent"),
]

# Domain: user is a ZI Bondhu technician and/or plumber.
FRIEND_USER_DOMAIN = [
    "|",
    ("is_technician", "=", True),
    ("is_plumber", "=", True),
]


def user_is_friend(user):
    """True when the user has at least one Friend role flag.

    Uses sudo: portal Friend users are blocked by the global res.users
    record rule when reading their own share/role flags.
    """
    user = user.sudo()
    return bool(user.is_technician or user.is_plumber)


TECHNICIAN_SERVICE_CHARGE_XMLID = (
    "zi_bondhu_app.product_template_technician_service_charge"
)

ICP_EXTERNAL_CRM_OUTBOUND_ENABLED = "friend_app.external_crm_outbound_enabled"
ICP_EXTERNAL_CRM_BASE_URL = "friend_app.external_crm_base_url"
ICP_EXTERNAL_CRM_AUTHORIZATION = "friend_app.external_crm_authorization"
ICP_EXTERNAL_CRM_SYNC_SEND = "friend_app.external_crm_sync_send"

EXTERNAL_CRM_PATH_UPDATE_STATUS = "/api/v1/service-request/update-status"
EXTERNAL_CRM_PATH_UPDATE_TECHNICIAN = "/api/v1/service-request/update-technician"
EXTERNAL_CRM_PATH_UPDATE_INVOICE = "/api/v1/service-request/update-invoice"
EXTERNAL_CRM_PATH_UPDATE_BARCODE = "/api/v1/service-request/update-barcode"

HELPDESK_STAGE_ASSIGNED_XMLID = "zi_bondhu_app.helpdesk_ticket_stage_assigned"
HELPDESK_STAGE_REVIEW_XMLID = "zi_bondhu_app.helpdesk_ticket_stage_review"
HELPDESK_STAGE_PAYMENT_REQUESTED_XMLID = (
    "zi_bondhu_app.helpdesk_ticket_stage_payment_requested"
)
HELPDESK_STAGE_AWAITING_XMLID = "helpdesk_mgmt.helpdesk_ticket_stage_awaiting"
HELPDESK_STAGE_NEW_XMLID = "helpdesk_mgmt.helpdesk_ticket_stage_new"
HELPDESK_STAGE_DONE_XMLID = "helpdesk_mgmt.helpdesk_ticket_stage_done"
HELPDESK_STAGE_CANCELLED_XMLID = "helpdesk_mgmt.helpdesk_ticket_stage_cancelled"
HELPDESK_STAGE_REJECTED_XMLID = "helpdesk_mgmt.helpdesk_ticket_stage_rejected"

HELPDESK_STAGE_EXCLUDED_FROM_ACTIVE_LIST_XMLIDS = (
    HELPDESK_STAGE_NEW_XMLID,
    HELPDESK_STAGE_DONE_XMLID,
    HELPDESK_STAGE_CANCELLED_XMLID,
    HELPDESK_STAGE_REJECTED_XMLID,
)

EXTERNAL_CRM_STATUS_PENDING = "pending"
EXTERNAL_CRM_STATUS_ASSIGNED = "assigned"
EXTERNAL_CRM_STATUS_IN_PROGRESS = "in_progress"
EXTERNAL_CRM_STATUS_REVIEW = "review"
EXTERNAL_CRM_STATUS_COMPLETED = "completed"
EXTERNAL_CRM_STATUS_CANCELLED = "cancelled"

EXTERNAL_CRM_STAGE_STATUS_XMLIDS = (
    ("helpdesk_mgmt.helpdesk_ticket_stage_awaiting", EXTERNAL_CRM_STATUS_PENDING),
    (HELPDESK_STAGE_ASSIGNED_XMLID, EXTERNAL_CRM_STATUS_ASSIGNED),
    ("helpdesk_mgmt.helpdesk_ticket_stage_in_progress", EXTERNAL_CRM_STATUS_IN_PROGRESS),
    (HELPDESK_STAGE_REVIEW_XMLID, EXTERNAL_CRM_STATUS_REVIEW),
    ("helpdesk_mgmt.helpdesk_ticket_stage_done", EXTERNAL_CRM_STATUS_COMPLETED),
    ("helpdesk_mgmt.helpdesk_ticket_stage_cancelled", EXTERNAL_CRM_STATUS_CANCELLED),
)
