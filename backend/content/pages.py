"""
What Admin → Website → Website content can edit: one tab per page of the website, its sections, and in
each section the lines and photos in the order the page shows them.

A line's key is what the website asks for (`t('home.eyebrow', …)` in website/src/data). Its default is the
website's own wording, kept in both places: content/tests.py checks that they match. Each line gets a row
in the database on `migrate` (content/apps.py); rows that were edited are never overwritten.

Photos: `ratio` is the shape the photo is cropped to when the website is built, `cutout` a dish with no
background. The sizes they are made in are in website/scripts/photos.mjs.
"""

from functools import lru_cache

HOURS_KEY = "venue.hours"


def line(key, label, default, *, kind="text", max=None, help=""):
    if kind in ("text", "long") and max is None:
        # room to grow without breaking the layout: half as long again as the original
        max = 600 if kind == "long" else (len(default) * 3 // 20 + 1) * 10 if len(default) > 26 else 40
    return {"key": key, "label": label, "default": default, "kind": kind, "max": max, "help": help}


def section(title, *fields, note="", images=()):
    return {"title": title, "note": note, "fields": list(fields), "images": list(images)}


PAGES = (
    {
        "id": "venue", "label": "Venue details", "path": "/visit/",
        "intro": "These show on every page of the website.",
        "sections": [
            section(
                "Opening hours",
                line(HOURS_KEY, "Opening hours", [
                    {"days": "Monday – Saturday", "open": "7:00am", "close": "4:00pm"},
                    {"days": "Sunday", "open": "8:00am", "close": "4:00pm"},
                ], kind="hours", help=(
                    "The footer, the Visit page and Google follow these. Pickup orders are checked against them from the moment you save: "
                    "the last pickup is 15 minutes before closing. Menu and About also say “seven till four” in their own words."
                )),
            ),
            section(
                "Contact",
                line("venue.phone", "Phone", "0405 555 442", kind="phone"),
                line("venue.address1", "Address", "Shop 9, 163/169 Fosters Rd,", max=60),
                line("venue.address2", "Suburb, state, postcode", "Lightsview SA 5085", max=60),
            ),
            section(
                "Social media",
                line("venue.instagram_handle", "Instagram name", "@lumilane.adl", kind="handle"),
                line("venue.instagram", "Instagram link", "https://www.instagram.com/lumilane.adl/?hl=en", kind="url"),
                line("venue.tiktok", "TikTok link", "https://www.tiktok.com/@lumi.lane", kind="url"),
                line("venue.facebook", "Facebook link", "https://www.facebook.com/profile.php?id=61562074355905&mibextid=LQQJ4d", kind="url"),
            ),
            section(
                "Search and sharing",
                line("meta.description", "Line for Google", (
                    "Lumi Lane is a modern Australian coffee house and bar in Lightsview, Adelaide. All-day brunch with a "
                    "Middle Eastern accent, specialty coffee, açai bowls and South Australian wine."
                ), kind="long", max=220),
                images=["og"],
            ),
        ],
    },
    {
        "id": "home", "label": "Home", "path": "/",
        "sections": [
            section(
                "Top of the page",
                line("home.eyebrow", "Small line", "Brewed & Baked Fresh Daily", max=40, help="Also under Explore Lumi Lane, further down."),
                line("home.coffee.line1", "Coffee", "Espresso. Milk.", max=22),
                line("home.coffee.line2", "Coffee, second line", "Crema. Long\u00a0Blacks.", max=24),
                line("home.choco.line1", "Hot chocolate", "Cocoa. Milk.", max=22),
                line("home.choco.line2", "Hot chocolate, second line", "Marshmallow. Warmth.", max=24),
                line("home.food.line1", "Eggs", "Eggs. Sourdough.", max=22),
                line("home.food.line2", "Eggs, second line", "Tomato. Chilli Jam.", max=24),
                line("home.mezze.line1", "Mezze", "Hummus. Pita.", max=22),
                line("home.mezze.line2", "Mezze, second line", "Olives. Beetroot.", max=24),
                line("home.burger.line1", "Burger", "Bacon. Egg.", max=22),
                line("home.burger.line2", "Burger, second line", "Cheese. Brioche.", max=24),
                note="Five dishes take turns in the middle, each with its own two lines.",
                images=["coffee", "choco", "food", "mezze", "burger"],
            ),
            section(
                "Our story",
                line("home.story.title1", "Title", "A coffee house", max=24),
                line("home.story.title2", "Title, in orange", "with a long table.", max=28),
                line("home.story.text", "Text", (
                    "In Lightsview, we serve specialty coffee and all-day Australian brunch with a Middle Eastern accent."
                ), kind="long", max=220),
                line("home.story.link", "Link to About", "Read our story", max=30),
                images=["home-story"],
            ),
            section(
                "The three links",
                line("home.link.book", "Book a Table, line", "Plan breakfast, brunch or a drink at our Lightsview coffee house."),
                line("home.link.club", "Coffee Club, line", "Eight coffees, the next one's on us. A proposed programme."),
                note="The line under Menu is the introduction of the Menu page.",
            ),
        ],
    },
    {
        "id": "menu", "label": "Menu", "path": "/menu/",
        "intro": "Dishes, prices and sold-out items are in Menu, Items & prices.",
        "link": {"label": "Open Items & prices", "url": "admin:menu_menuitem_changelist", "perm": "menu.view_menuitem"},
        "sections": [
            section(
                "Top of the page",
                line("menu.eyebrow", "Small line", "Our Menu", max=30),
                line("menu.title", "Title", "Brunch, coffee & everything in between."),
                line("menu.intro", "Introduction", "All-day favourites, coffee, bowls and evening pours."),
            ),
            section(
                "End of the page",
                line("menu.cta_title", "Title", "Stay a little longer."),
                line("menu.cta_text", "Line under it", "Found something you like?"),
                line("menu.cta_label", "Button", "Book a Table", max=24),
            ),
            section(
                "Menu overview",
                line("mega.eyebrow", "Small line", "Our Menu", max=30),
                line("mega.title", "Title", "Four ways to spend the day."),
                line("mega.hours_line", "Hours in words", "Seven till four; eight on Sundays.", help="Change this too when the opening hours change."),
                line("mega.full_menu_label", "Button", "See the full menu", max=28),
                note="The panel that slides down from Menu in the navigation.",
            ),
        ],
    },
    {
        "id": "about", "label": "About", "path": "/about/",
        "sections": [
            section(
                "Top of the page",
                line("about.eyebrow", "Small line", "Lumi Lane · Lightsview, SA"),
                line("about.title1", "Title", "A coffee house", max=24),
                line("about.title2", "Title, second line", "with a long table.", max=28),
                line("about.intro", "Introduction", (
                    "Lumi Lane is a modern Australian coffee house and bar in Lightsview, built around long brunches, "
                    "good coffee and the kind of table you don’t rush to leave."
                ), kind="long"),
                line("about.story_label", "Beside the tall photo, small line", "Our story", max=30),
                line("about.story_line", "Beside the tall photo", "Good coffee. Long lunches. Always room for one more.", max=90),
                images=["about-breakfast-burger", "about-drink-pour"],
            ),
            section(
                "The day",
                line("about.life_label", "Small line", "Life at Lumi Lane", max=30),
                line("about.day_title", "Title", "From seven till four", help="Change this too when the opening hours change."),
                line("about.day_text", "Text", (
                    "Start with an espresso, settle in for brunch or stay for a glass of South Australian wine and a few plates to share."
                ), kind="long", max=300),
                line("about.scroll.label", "Photo 1", "From the kitchen", max=30),
                line("about.scroll.line1", "Photo 1, first line", "Warm cinnamon scrolls.", max=36),
                line("about.scroll.line2", "Photo 1, second line", "Soft serve on the side.", max=36),
                line("about.mezze.label", "Photo 2", "For the table", max=30),
                line("about.mezze.line1", "Photo 2, first line", "A little of everything.", max=36),
                line("about.mezze.line2", "Photo 2, second line", "Plenty to share.", max=36),
                line("about.dessert.label", "Photo 3", "Something sweet", max=30),
                line("about.dessert.line1", "Photo 3, first line", "Chocolate cupcake.", max=36),
                line("about.dessert.line2", "Photo 3, second line", "Dark chocolate shards.", max=36),
                images=["about-cinnamon-scroll", "about-mezze-share", "about-chocolate-dessert"],
            ),
            section(
                "The kitchen",
                line("about.kitchen_title", "Title", "Modern Australian, seasoned Middle Eastern."),
                line("about.kitchen", "Text", (
                    "The kitchen cooks Australian brunch with a Middle Eastern accent: labneh under poached eggs, "
                    "za’atar on smashed avocado, beetroot hummus beside falafel, pomegranate over crisp cauliflower. "
                    "Familiar plates, seasoned the way we grew up eating."
                ), kind="long"),
                line("about.coffee.label", "Column 1", "Coffee", max=20),
                line("about.coffee.line1", "Column 1, first line", "Espresso from open,"),
                line("about.coffee.line2", "Column 1, second line", "long blacks through the morning."),
                line("about.kitchen.label", "Column 2", "Kitchen", max=20),
                line("about.kitchen.line1", "Column 2, first line", "All-day brunch,"),
                line("about.kitchen.line2", "Column 2, second line", "seven till four; eight on Sundays.", help="Change this too when the opening hours change."),
                line("about.bar.label", "Column 3", "Bar", max=20),
                line("about.bar.line1", "Column 3, first line", "South Australian wine by the glass,"),
                line("about.bar.line2", "Column 3, second line", "a short cocktail list and small plates."),
                images=["about-brunch-spread"],
            ),
            section(
                "The neighbourhood",
                line("about.neighbourhood_title", "Title", "A place to stay a little longer."),
                line("about.neighbourhood", "Text", (
                    "We’re on Fosters Road in Lightsview. Drop by for a coffee, meet someone for brunch or bring the whole "
                    "table together for an occasion."
                ), kind="long", max=300),
                images=["about-brunch-plate"],
            ),
        ],
    },
    {
        "id": "visit", "label": "Visit", "path": "/visit/",
        "intro": "The address, the phone number and the hours are in Venue details.",
        "sections": [
            section(
                "Top of the page",
                line("visit.eyebrow", "Small line", "Visit Us", max=30),
                line("visit.title", "Title", "Come for the coffee, stay for the vibe."),
            ),
            section(
                "Getting here",
                line("visit.getting_here_title", "Title", "Getting Here", max=30),
                line("visit.getting_here", "Text", (
                    "Street parking along Fosters Rd, with the Lightsview shopping precinct next door. Walk-ins welcome; "
                    "larger groups are better booked ahead."
                ), kind="long"),
                images=["storefront"],
            ),
        ],
    },
    {
        "id": "book", "label": "Book", "path": "/book/",
        "sections": [
            section(
                "Booking page",
                line("book.eyebrow", "Small line", "Book a Table", max=30),
                line("book.title", "Title", "Keep a seat for you.", max=40),
                line("book.intro", "Introduction", "Join us in Lightsview for breakfast, brunch, lunch, coffee or a drink."),
                line("book.sub_intro", "Second line", "Choose your preferred date and time and send us your reservation request."),
                line("book.submit_label", "Send button", "Request a Table", max=28),
            ),
        ],
    },
    {
        "id": "news", "label": "News", "path": "/news/",
        "intro": "These are the words around the posts. The posts themselves are in News & stories.",
        "link": {"label": "Open News & stories", "url": "admin:content_newspost_changelist", "perm": "content.view_newspost"},
        "sections": [
            section(
                "News page",
                line("news.eyebrow", "Small line", "Lumi News", max=30),
                line("news.title", "Title", "What’s brewing on the lane."),
                line("news.intro", "Introduction", "New dishes, events, offers and stories from the coffee house."),
                line("news.empty", "When there are no posts", "No news just yet. Check back soon."),
            ),
        ],
    },
    {
        "id": "rewards", "label": "Coffee Club", "path": "/loyalty/",
        "intro": "These are only the words. Stamps, rewards and terms are in Loyalty programme.",
        "link": {"label": "Open Loyalty programme", "url": "admin:content_loyaltyprogram_changelist", "perm": "content.view_loyaltyprogram"},
        "sections": [
            section(
                "How the programme works",
                line("rewards.eyebrow", "Small line", "How it works", max=30),
                line("rewards.title", "Title", "Every visit counts."),
                line("rewards.intro", "Introduction", "Collect a stamp each visit and we’ll treat you on us."),
                line("rewards.inactive", "When the programme is paused", "Our loyalty programme is taking a short break. Ask the team in store."),
            ),
        ],
    },
)


def _dish(label):
    return {"label": label, "where": "The dish with no background, here and under Explore Lumi Lane", "cutout": True, "current": ""}


IMAGES = {
    "og": {"label": "Picture for shared links", "where": "Shown when the website is shared on Facebook, Messenger or WhatsApp", "ratio": [1200, 630], "current": "/og.jpg"},
    "coffee": _dish("Coffee"),
    "choco": _dish("Hot chocolate"),
    "food": _dish("Eggs"),
    "mezze": _dish("Mezze"),
    "burger": _dish("Burger"),
    "home-story": {"label": "Beside the story", "where": "The wide photo beside the text", "ratio": [16, 10], "current": "/assets/img/about-drink-pour-800.webp"},
    "about-breakfast-burger": {"label": "Large photo", "where": "The wide photo at the top", "ratio": [3, 2]},
    "about-drink-pour": {"label": "Tall photo", "where": "Beside the large photo", "ratio": [4, 5]},
    "about-cinnamon-scroll": {"label": "Photo 1", "where": "The first of the three", "ratio": [4, 5]},
    "about-mezze-share": {"label": "Photo 2", "where": "The second of the three", "ratio": [3, 4]},
    "about-chocolate-dessert": {"label": "Photo 3", "where": "The last of the three", "ratio": [4, 5]},
    "about-brunch-spread": {"label": "The table", "where": "The large photo under the text", "ratio": [4, 3]},
    "about-brunch-plate": {"label": "Very wide photo", "where": "Across the whole screen: a photo taken from far enough back works best", "ratio": [2, 1]},
    "storefront": {"label": "The shopfront", "where": "Beside the address", "ratio": [4, 3]},
}
for _slot, _info in IMAGES.items():
    _info["current"] = _info.get("current") or f"/assets/img/{_slot}-800.webp"


def page(page_id):
    return next((p for p in PAGES if p["id"] == page_id), None)


def page_fields(p):
    return [field for part in p["sections"] for field in part["fields"]]


@lru_cache(maxsize=1)
def fields():
    """key → its line, for every page."""
    return {field["key"]: field for p in PAGES for field in page_fields(p)}
