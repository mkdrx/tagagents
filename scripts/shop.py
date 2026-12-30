"""The fictional online shop: a clean tracking plan plus the pools of things that go wrong.

The pools for judgment issues and decoys are split into `dev` and `test`. Prompts are tuned
on `dev` only, so the test score is not inflated by examples seen during tuning.
"""

from collections.abc import Callable
from random import Random
from typing import Any, NamedTuple

from tagagents.schemas import ConsentType, EventSpec, ParamSpec, ParamType

# Builds one value. The dict is shared by all parameters of an event, so related values agree.
Maker = Callable[[Random, dict[str, Any]], Any]

PRODUCTS = [
    {"id": "SKU-10452", "name": "Trail Backpack 30L", "price": 89.95},
    {"id": "SKU-20817", "name": "Wool Beanie", "price": 19.49},
    {"id": "SKU-31190", "name": "Steel Water Bottle", "price": 24.95},
    {"id": "SKU-40763", "name": "Camping Lantern", "price": 39.49},
]
PAGES = [
    {"path": "/", "title": "Home"},
    {"path": "/sale", "title": "Winter Sale"},
    {"path": "/about", "title": "About Us"},
    {"path": "/help", "title": "Help Center"},
]
FILES = [
    {"name": "size-guide.pdf", "kb": 212},
    {"name": "catalog.pdf", "kb": 3870},
    {"name": "care-instructions.pdf", "kb": 148},
]


def one_of(*values: Any) -> Maker:
    return lambda rng, _: rng.choice(values)


def field(records: list[dict[str, Any]], key: str) -> Maker:
    """A field of a record. Every parameter of the same event reads the same record."""

    def make(rng: Random, shared: dict[str, Any]) -> Any:
        record = shared.setdefault(str(id(records)), rng.choice(records))
        return record[key]

    return make


def integer(low: int, high: int) -> Maker:
    return lambda rng, _: rng.randint(low, high)


def money(low: int, high: int) -> Maker:
    # Always .95 or .49, so whole numbers only appear where a decoy puts them.
    return lambda rng, _: rng.randint(low, high) + rng.choice([0.95, 0.49])


def code(prefix: str) -> Maker:
    return lambda rng, _: f"{prefix}{rng.randint(10000, 99999)}"


Param = tuple[ParamSpec, Maker]


def text(name: str, description: str, maker: Maker, **kw: Any) -> Param:
    return ParamSpec(name=name, type=ParamType.STRING, description=description, **kw), maker


def choice(name: str, description: str, *allowed: str) -> Param:
    return text(name, description, one_of(*allowed), allowed_values=list(allowed))


def whole(name: str, description: str, maker: Maker) -> Param:
    return ParamSpec(name=name, type=ParamType.INTEGER, description=description), maker


def amount(name: str, description: str, maker: Maker | None = None) -> Param:
    spec = ParamSpec(name=name, type=ParamType.NUMBER, description=description)
    return spec, maker or money(15, 180)


def flag(name: str, description: str) -> Param:
    spec = ParamSpec(name=name, type=ParamType.BOOLEAN, description=description)
    return spec, one_of(True, False)


def currency() -> Param:
    return choice("currency", "ISO 4217 currency code.", "EUR", "USD", "GBP")


def item_id() -> Param:
    return text("item_id", "Product SKU.", field(PRODUCTS, "id"))


def item_name() -> Param:
    return text("item_name", "Product name shown to the user.", field(PRODUCTS, "name"))


def coupon() -> Param:
    return text(
        "coupon",
        "Coupon code, if one was applied. Some coupons cover the full order value.",
        one_of("WINTER10", "FREESHIP"),
        required=False,
    )


def gclid() -> Param:
    return text(
        "gclid",
        "Google Ads click ID. Only sent when ad_storage is granted.",
        code("Cj0KCQ"),
        required=False,
        required_consent=[ConsentType.ADS],
    )


class EventTemplate(NamedTuple):
    spec: EventSpec
    makers: dict[str, Maker]


def event(name: str, description: str, *params: Param, consent: bool = True) -> EventTemplate:
    spec = EventSpec(
        name=name,
        description=description,
        parameters=[p for p, _ in params],
        required_consent=[ConsentType.ANALYTICS] if consent else [],
    )
    return EventTemplate(spec, {p.name: maker for p, maker in params})


def clean_events() -> list[EventTemplate]:
    login_methods = ("email", "google", "apple")
    return [
        event(
            "page_view",
            "A page finishes loading.",
            text("page_path", "URL path without query string.", field(PAGES, "path")),
            text("page_title", "Document title.", field(PAGES, "title")),
            gclid(),
        ),
        event(
            "view_item_list",
            "A category or search results grid is shown.",
            text("list_name", "Name of the product list.", one_of("Bags", "Hats", "Camping")),
            whole("item_count", "Number of products shown.", integer(4, 48)),
        ),
        event(
            "view_item",
            "A product detail page is shown.",
            item_id(),
            item_name(),
            amount("price", "Unit price.", field(PRODUCTS, "price")),
            currency(),
        ),
        event(
            "add_to_cart",
            "The user adds a product to the cart.",
            item_id(),
            item_name(),
            whole("quantity", "Units added.", integer(1, 4)),
            amount("price", "Unit price.", field(PRODUCTS, "price")),
            currency(),
        ),
        event(
            "remove_from_cart",
            "The user removes a product from the cart.",
            item_id(),
            whole("quantity", "Units removed.", integer(1, 4)),
        ),
        event(
            "begin_checkout",
            "The user starts the checkout.",
            amount("value", "Cart total."),
            currency(),
            whole("item_count", "Units in the cart.", integer(1, 8)),
            coupon(),
        ),
        event(
            "add_payment_info",
            "The user submits payment details.",
            choice("payment_type", "Payment method.", "credit_card", "paypal", "bank_transfer"),
            amount("value", "Cart total."),
            currency(),
        ),
        event(
            "purchase",
            "An order is confirmed and paid.",
            text("transaction_id", "Unique order ID.", code("ORD-")),
            amount("value", "Order total after discounts."),
            currency(),
            choice("shipping_tier", "Shipping option.", "standard", "express", "pickup"),
            flag("is_first_order", "Whether this is the customer's first order."),
            coupon(),
            gclid(),
        ),
        event(
            "refund",
            "An order is refunded.",
            text("transaction_id", "ID of the refunded order.", code("ORD-")),
            amount("value", "Refunded amount."),
            currency(),
            choice("reason", "Refund reason.", "damaged", "wrong_item", "changed_mind"),
        ),
        event(
            "sign_up",
            "A new account is created.",
            choice("method", "Sign-up method.", *login_methods),
            flag("marketing_opt_in", "Whether the user accepted marketing emails."),
            gclid(),
        ),
        event(
            "login",
            "An existing user signs in.",
            choice("method", "Login method.", *login_methods),
        ),
        event(
            "search",
            "The user submits a site search.",
            text("search_term", "Text the user typed.", one_of("tent", "red hat", "bottle")),
            whole("results_count", "Number of results.", integer(0, 60)),
        ),
        event(
            "generate_lead",
            "The user sends the contact form.",
            text("form_name", "Name of the form.", one_of("Contact", "Bulk Order", "Support")),
            gclid(),
        ),
        event(
            "newsletter_signup",
            "The user subscribes to the newsletter.",
            choice("placement", "Where the form was shown.", "footer", "popup", "checkout"),
        ),
        event(
            "file_download",
            "The user downloads a file.",
            text("file_name", "File name.", field(FILES, "name")),
            whole("file_size_kb", "File size in kilobytes.", field(FILES, "kb")),
        ),
        event(
            "share",
            "The user shares a product link.",
            choice("channel", "Where it was shared.", "whatsapp", "email", "copy_link"),
            item_id(),
        ),
        event(
            "consent_update",
            "The user saves the cookie banner. Sent regardless of the choice made.",
            choice("source", "Where consent was changed.", "banner", "settings_page"),
            consent=False,
        ),
    ]


class Duplicate(NamedTuple):
    original: str
    name: str
    description: str


class Rename(NamedTuple):
    """A clear name replaced by a vague one. `param` is None when the event is renamed."""

    event: str
    param: str | None
    new_name: str
    description: str


class BadValue(NamedTuple):
    """Passes every exact check but makes no sense."""

    event: str
    param: str
    value: Any


class DecoyValue(NamedTuple):
    event: str
    params: dict[str, Any]
    param: str | None
    note: str
    deny_consent: bool = False


DUPLICATES: dict[str, list[Duplicate]] = {
    "dev": [
        Duplicate("newsletter_signup", "newsletter_subscribe", "User joins the newsletter list."),
        Duplicate("view_item", "product_view", "The product page is opened."),
    ],
    "test": [
        Duplicate("sign_up", "registration_complete", "User finishes registering an account."),
        Duplicate("add_to_cart", "cart_add", "A product is put in the cart."),
        Duplicate("purchase", "order_completed", "Payment succeeded and the order was placed."),
        Duplicate("login", "user_signed_in", "A returning user logs in."),
        Duplicate("search", "site_search", "A query is sent from the search box."),
        Duplicate("refund", "order_refunded", "Money is returned for an order."),
    ],
}

RENAMES: dict[str, list[Rename]] = {
    "dev": [
        Rename("file_download", None, "event_12", "Fires on the button."),
        Rename("generate_lead", "form_name", "data1", "Value from the form."),
        Rename("add_to_cart", "quantity", "val2", "Second value."),
    ],
    "test": [
        Rename("share", None, "click_2", "Fires on click."),
        Rename("remove_from_cart", None, "action_b", "Cart action."),
        Rename("begin_checkout", None, "step_x", "Next step."),
        Rename("view_item_list", "list_name", "info", "Extra info."),
        Rename("add_payment_info", "payment_type", "pt", "Type."),
        Rename("file_download", "file_size_kb", "num", "A number."),
        Rename("newsletter_signup", "placement", "field_3", "Third field."),
        Rename("generate_lead", "form_name", "misc", "Miscellaneous."),
    ],
    # The hard datasets only rename things that no twin below depends on.
    "tune": [
        Rename("share", None, "event_7", "Fires on tap."),
        Rename("newsletter_signup", "placement", "p1", "First parameter."),
        Rename("consent_update", "source", "data_s", "Data."),
    ],
    "hard": [
        Rename("share", None, "interaction_3", "User interaction."),
        Rename("newsletter_signup", "placement", "attr_2", "Attribute."),
        Rename("consent_update", "source", "var_c", "Variable."),
        Rename("purchase", "shipping_tier", "opt", "Option."),
        Rename("sign_up", "marketing_opt_in", "flag_b", "Yes or no."),
    ],
}

BAD_VALUES: dict[str, list[BadValue]] = {
    "dev": [
        BadValue("page_view", "page_title", "undefined"),
        BadValue("search", "search_term", "[object Object]"),
        BadValue("begin_checkout", "value", -49.95),
    ],
    "test": [
        BadValue("page_view", "page_title", "{{Page Title}}"),
        BadValue("page_view", "page_path", "null"),
        BadValue("purchase", "transaction_id", "N/A"),
        BadValue("purchase", "value", 99999999.99),
        BadValue("view_item", "item_name", "asdf asdf"),
        BadValue("view_item", "price", -1.0),
        BadValue("add_to_cart", "item_name", "TODO"),
        BadValue("refund", "transaction_id", "undefined"),
        BadValue("search", "results_count", -1),
        BadValue("remove_from_cart", "item_id", "NaN"),
    ],
}

DECOYS: dict[str, list[DecoyValue]] = {
    "dev": [
        DecoyValue(
            "view_item",
            {"item_id": "SKU-52208", "item_name": "Test Tube Vase", "price": 14.95},
            "item_name",
            "Real product name.",
        ),
        DecoyValue(
            "purchase", {"value": 0, "coupon": "GIFT100"}, "value", "Coupon covers the full order."
        ),
        DecoyValue("consent_update", {}, None, "Allowed without consent.", deny_consent=True),
    ],
    "test": [
        DecoyValue(
            "add_to_cart",
            {"item_id": "SKU-61935", "item_name": "Null Island Map", "price": 12.49},
            "item_name",
            "Real product.",
        ),
        DecoyValue("search", {"search_term": "error 404 t-shirt"}, "search_term", "Real search."),
        DecoyValue("search", {"results_count": 0}, "results_count", "A search with no results."),
        DecoyValue("add_payment_info", {"value": 50}, "value", "An integer is a valid number."),
        DecoyValue(
            "begin_checkout", {"value": 0, "coupon": "GIFT100"}, "value", "Coupon covers the cart."
        ),
        DecoyValue("consent_update", {}, None, "Allowed without consent.", deny_consent=True),
    ],
}


# --- Hard datasets ----------------------------------------------------------
#
# Every entry is a pair of twins: a trap (looks wrong, but the plan or the rest of the event
# explains it) and a real issue that looks much the same. A dataset uses one of the two, so
# neither "reject whatever has an excuse" nor "report whatever looks odd" scores well.


class TwinValue(NamedTuple):
    """`trap` and `real` are merged into one event. None removes an optional parameter."""

    event: str
    param: str
    description: str  # replaces the plan's description and holds the rule that decides
    trap: dict[str, Any]
    real: dict[str, Any]


class TwinPair(NamedTuple):
    """A second event next to `original`: a different action (trap) or the same one (real)."""

    original: str
    trap_name: str
    trap_description: str
    real_name: str
    real_description: str


BACKPACK = {"item_id": "SKU-10452", "item_name": "Trail Backpack 30L"}
ORDER_ID = "ORD- and five digits"

TWIN_VALUES: dict[str, list[TwinValue]] = {
    "tune": [
        TwinValue(
            "purchase",
            "value",
            "Order total after discounts. At most 2,000, except business orders (coupon B2B).",
            {"value": 18450.0, "coupon": "B2B"},
            {"value": 18450.0, "coupon": None},
        ),
        TwinValue(
            "begin_checkout",
            "item_count",
            "Units in the cart. At most 20, except team orders (coupon TEAMKIT).",
            {"item_count": 150, "coupon": "TEAMKIT"},
            {"item_count": 150, "coupon": None},
        ),
        TwinValue(
            "add_to_cart",
            "price",
            "Unit price. Only free gifts, with an item_id starting with GIFT-, cost 0.",
            {"item_id": "GIFT-00311", "item_name": "Sticker Set", "price": 0},
            {**BACKPACK, "price": 0},
        ),
        TwinValue(
            "add_to_cart",
            "item_name",
            "Product name shown to the user.",
            {"item_id": "SKU-70116", "item_name": "Dummy Weight Training Bag", "price": 45.95},
            {"item_id": "SKU-70116", "item_name": "Dummy Product", "price": 45.95},
        ),
        TwinValue(
            "view_item",
            "price",
            "Unit price. Only products marked (Clearance) cost less than 5.",
            {"item_id": "SKU-70220", "item_name": "Wool Socks (Clearance)", "price": 0.5},
            {**BACKPACK, "price": 0.5},
        ),
        TwinValue(
            "remove_from_cart",
            "quantity",
            "Units removed, or -1 when the user empties the whole cart.",
            {"quantity": -1},
            {"quantity": -4},
        ),
        TwinValue(
            "refund",
            "value",
            "Refunded amount. Negative only when reason is changed_mind and the return fee is "
            "higher than the refund.",
            {"value": -4.95, "reason": "changed_mind"},
            {"value": -4.95, "reason": "damaged"},
        ),
        TwinValue(
            "refund",
            "transaction_id",
            f"ID of the refunded order: {ORDER_ID}, or MANUAL- and the date for phone refunds.",
            {"transaction_id": "MANUAL-20261103"},
            {"transaction_id": "MANUAL-YYYYMMDD"},
        ),
        TwinValue(
            "search",
            "search_term",
            "Text exactly as the user typed it, including random words.",
            {"search_term": "test test", "results_count": 0},
            {"search_term": "${searchTerm}", "results_count": 0},
        ),
        TwinValue(
            "file_download",
            "file_name",
            "File name.",
            {"file_name": "undefined-peaks-route.pdf", "file_size_kb": 940},
            {"file_name": "undefined.pdf", "file_size_kb": 940},
        ),
        TwinValue(
            "view_item_list",
            "item_count",
            "Number of products shown, at most 48. 999 means the user chose 'show all'.",
            {"item_count": 999},
            {"item_count": 9999},
        ),
        TwinValue(
            "view_item_list",
            "list_name",
            "Name of the product list. The range for beginners is called Default.",
            {"list_name": "Default"},
            {"list_name": "list_name"},
        ),
        TwinValue(
            "page_view",
            "page_path",
            "URL path without query string. Brand pages are /brands/ and the brand name.",
            {"page_path": "/brands/nan-outdoor", "page_title": "NaN Outdoor"},
            {"page_path": "/brands/undefined", "page_title": "Brands"},
        ),
        TwinValue(
            "generate_lead",
            "form_name",
            "Name of the form.",
            {"form_name": "Demo Day"},
            {"form_name": "[form name]"},
        ),
    ],
    "hard": [
        TwinValue(
            "purchase",
            "value",
            "Order total after discounts. Only a coupon can bring it down to 0.",
            {"value": 0, "coupon": "GIFT100"},
            {"value": 0, "coupon": None},
        ),
        TwinValue(
            "purchase",
            "transaction_id",
            f"Unique order ID: {ORDER_ID}, or ORD-NA- and five digits for North America.",
            {"transaction_id": "ORD-NA-48213"},
            {"transaction_id": "ORD-NA"},
        ),
        TwinValue(
            "begin_checkout",
            "value",
            "Cart total. Only a coupon can bring it down to 0.",
            {"value": 0, "coupon": "FULLGIFT"},
            {"value": 0, "coupon": None},
        ),
        TwinValue(
            "add_to_cart",
            "quantity",
            "Units added. Schools and clubs order up to 1,000 units at once.",
            {"quantity": 850},
            {"quantity": 850000},
        ),
        TwinValue(
            "add_to_cart",
            "item_name",
            "Product name shown to the user.",
            {"item_id": "SKU-81042", "item_name": "Undefined Horizons Poster", "price": 14.95},
            {"item_id": "SKU-81042", "item_name": "undefined", "price": 14.95},
        ),
        TwinValue(
            "view_item",
            "price",
            "Unit price. Only fabric samples are sold for 0.01.",
            {"item_id": "SKU-81377", "item_name": "Tent Fabric Sample", "price": 0.01},
            {**BACKPACK, "price": 0.01},
        ),
        TwinValue(
            "view_item",
            "item_name",
            "Product name shown to the user.",
            {"item_id": "SKU-81509", "item_name": "Sample Pack Energy Bars", "price": 9.95},
            {"item_id": "SKU-81509", "item_name": "Sample Product Name", "price": 9.95},
        ),
        TwinValue(
            "remove_from_cart",
            "quantity",
            "Units removed, at least 1. Schools and clubs order up to 1,000 units at once.",
            {"quantity": 600},
            {"quantity": 0},
        ),
        TwinValue(
            "add_payment_info",
            "value",
            "Cart total. Carts above 5,000 can only be paid by bank_transfer.",
            {"value": 12450.0, "payment_type": "bank_transfer"},
            {"value": 12450.0, "payment_type": "paypal"},
        ),
        TwinValue(
            "refund",
            "value",
            "Refunded amount. 0 only when reason is wrong_item and the product was exchanged.",
            {"value": 0, "reason": "wrong_item"},
            {"value": 0, "reason": "changed_mind"},
        ),
        TwinValue(
            "refund",
            "transaction_id",
            f"ID of the refunded order: {ORDER_ID}, or POS- and five digits for store orders.",
            {"transaction_id": "POS-00000"},
            {"transaction_id": "POS-#####"},
        ),
        TwinValue(
            "search",
            "search_term",
            "Text exactly as the user typed it, including random keys.",
            {"search_term": "asdfgh", "results_count": 0},
            {"search_term": "[object Object]", "results_count": 0},
        ),
        TwinValue(
            "search",
            "results_count",
            "Number of results, or -1 when the search timed out.",
            {"results_count": -1},
            {"results_count": -7},
        ),
        TwinValue(
            "file_download",
            "file_size_kb",
            "File size in kilobytes, rounded down. Only .txt files are smaller than 1 KB.",
            {"file_name": "packing-list.txt", "file_size_kb": 0},
            {"file_name": "catalog.pdf", "file_size_kb": 0},
        ),
        TwinValue(
            "view_item_list",
            "item_count",
            "Number of products shown. 0 when no product matches. The shop sells 400 products.",
            {"item_count": 0},
            {"item_count": 40000},
        ),
        TwinValue(
            "view_item_list",
            "list_name",
            "Name of the product list.",
            {"list_name": "Magazine Test Winners"},
            {"list_name": "test list 123"},
        ),
        TwinValue(
            "page_view",
            "page_title",
            "Document title. The journal has an article called Untitled.",
            {"page_path": "/journal/untitled", "page_title": "Untitled"},
            {"page_path": "/about", "page_title": "Untitled"},
        ),
        TwinValue(
            "generate_lead",
            "form_name",
            "Name of the form.",
            {"form_name": "Test a Tent"},
            {"form_name": "{{Form Name}}"},
        ),
    ],
}

TWIN_PAIRS: dict[str, list[TwinPair]] = {
    "tune": [
        TwinPair(
            "login",
            "session_refresh",
            "A saved session is renewed in the background, without the user signing in.",
            "signin_complete",
            "A user with an account signs in.",
        ),
        TwinPair(
            "sign_up",
            "email_verified",
            "The user confirms the email address of an account they already have.",
            "new_account",
            "Someone registers and gets an account.",
        ),
        TwinPair(
            "search",
            "search_clear",
            "The user empties the search box.",
            "run_search",
            "A visitor searches the site.",
        ),
        TwinPair(
            "refund",
            "refund_rejected",
            "The shop turns down a refund. No money is returned.",
            "refund_issued",
            "The shop pays the customer back.",
        ),
        TwinPair(
            "file_download",
            "file_preview",
            "The user opens a file in the browser without downloading it.",
            "document_download",
            "A visitor saves a document to their device.",
        ),
    ],
    "hard": [
        TwinPair(
            "purchase",
            "order_delivered",
            "The courier delivers an order that was paid earlier.",
            "checkout_success",
            "The customer's payment goes through and the order is final.",
        ),
        TwinPair(
            "sign_up",
            "sign_up_start",
            "The user opens the registration form. No account exists yet.",
            "account_created",
            "A visitor registers for an account.",
        ),
        TwinPair(
            "login",
            "login_failed",
            "The user enters wrong details and stays signed out.",
            "sign_in",
            "A returning customer enters their account.",
        ),
        TwinPair(
            "refund",
            "refund_request",
            "The customer asks for a refund. No money is returned yet.",
            "money_returned",
            "The customer gets the money for an order back.",
        ),
        TwinPair(
            "search",
            "search_filter",
            "The user narrows down the results of a search they already made.",
            "product_search",
            "A visitor looks for something with the search box.",
        ),
        TwinPair(
            "add_to_cart",
            "cart_quantity_update",
            "The user changes the quantity of a product that is already in the cart.",
            "basket_add",
            "A product is put in the basket.",
        ),
    ],
}

# Exact issues are found by code, so these pools need no dev/test split.
UNDOCUMENTED_EVENTS = ["wishlist_add", "chat_opened", "promo_banner_click", "video_start"]
UNDOCUMENTED_PARAMS = [("ab_variant", "B"), ("user_type", "guest"), ("app_version", "3.2.1")]
