"""
The website's editable wording, with the text it had before it moved to the admin.

Each entry becomes one row of Admin → Website → Page text the first time `migrate` runs
(and whenever a new key is added here). Rows that already exist are never overwritten,
so edits made in the admin are kept. The website keeps the same text as its fallback.

(page, key, label, default text, multiline)
"""

HOME, MENU, ABOUT, VISIT, BOOK, NEWS, REWARDS, FOOTER, VENUE = (
    "home", "menu", "about", "visit", "book", "news", "rewards", "footer", "venue",
)

PAGES = (
    (HOME, "Home page"),
    (MENU, "Menu page"),
    (ABOUT, "About page"),
    (VISIT, "Visit page"),
    (BOOK, "Booking page"),
    (NEWS, "News page"),
    (REWARDS, "Coffee Club page"),
    (VENUE, "Venue details"),
)

PARAGRAPHS = "Leave an empty line between paragraphs."

TEXTS = (
    # Home: the hero eyebrow and the two lines under each rotating dish.
    (HOME, "home.eyebrow", "Hero eyebrow", "Brewed & Baked Fresh Daily", False),
    (HOME, "home.coffee.line1", "Coffee photo · line 1", "Espresso. Milk.", False),
    (HOME, "home.coffee.line2", "Coffee photo · line 2", "Crema. Long Blacks.", False),
    (HOME, "home.choco.line1", "Hot chocolate photo · line 1", "Cocoa. Milk.", False),
    (HOME, "home.choco.line2", "Hot chocolate photo · line 2", "Marshmallow. Warmth.", False),
    (HOME, "home.food.line1", "Eggs photo · line 1", "Eggs. Sourdough.", False),
    (HOME, "home.food.line2", "Eggs photo · line 2", "Tomato. Chilli Jam.", False),
    (HOME, "home.mezze.line1", "Mezze photo · line 1", "Hummus. Pita.", False),
    (HOME, "home.mezze.line2", "Mezze photo · line 2", "Olives. Beetroot.", False),
    (HOME, "home.burger.line1", "Burger photo · line 1", "Bacon. Egg.", False),
    (HOME, "home.burger.line2", "Burger photo · line 2", "Cheese. Brioche.", False),
    # Menu page and the menu overlay opened from the bottom bar.
    (MENU, "menu.eyebrow", "Eyebrow", "Our Menu", False),
    (MENU, "menu.title", "Headline", "Brunch, coffee & everything in between.", False),
    (MENU, "menu.intro", "Intro", "All-day favourites, coffee, bowls and evening pours.", False),
    (MENU, "menu.cta_title", "Closing headline", "Stay a little longer.", False),
    (MENU, "menu.cta_text", "Closing line", "Found something you like?", False),
    (MENU, "menu.cta_label", "Closing button", "Book a Table", False),
    (MENU, "mega.eyebrow", "Menu overlay · eyebrow", "Our Menu", False),
    (MENU, "mega.title", "Menu overlay · headline", "Four ways to spend the day.", False),
    (MENU, "mega.hours_line", "Menu overlay · hours line", "Seven till four; eight on Sundays.", False),
    (MENU, "mega.full_menu_label", "Menu overlay · button", "See the full menu", False),
    # About.
    (ABOUT, "about.eyebrow", "Eyebrow", "Lumi Lane · Lightsview, SA", False),
    (ABOUT, "about.title1", "Headline · line 1", "A coffee house", False),
    (ABOUT, "about.title2", "Headline · line 2", "with a long table.", False),
    (ABOUT, "about.intro", "Intro", (
        "Lumi Lane is a modern Australian coffee house and bar in Lightsview, built around long brunches, "
        "good coffee and the kind of table you don’t rush to leave."
    ), True),
    (ABOUT, "about.day_title", "Day section · title", "From seven till four", False),
    (ABOUT, "about.coffee.label", "Coffee · label", "Coffee", False),
    (ABOUT, "about.coffee.line1", "Coffee · line 1", "Espresso from open,", False),
    (ABOUT, "about.coffee.line2", "Coffee · line 2", "long blacks through the morning.", False),
    (ABOUT, "about.kitchen.label", "Kitchen · label", "Kitchen", False),
    (ABOUT, "about.kitchen.line1", "Kitchen · line 1", "All-day brunch,", False),
    (ABOUT, "about.kitchen.line2", "Kitchen · line 2", "seven till four; eight on Sundays.", False),
    (ABOUT, "about.bar.label", "Bar · label", "Bar", False),
    (ABOUT, "about.bar.line1", "Bar · line 1", "South Australian wine by the glass,", False),
    (ABOUT, "about.bar.line2", "Bar · line 2", "a short cocktail list and small plates.", False),
    (ABOUT, "about.kitchen_title", "Kitchen section · title", "Modern Australian, seasoned Middle Eastern.", False),
    (ABOUT, "about.kitchen", "Kitchen section · text", (
        "The kitchen cooks Australian brunch with a Middle Eastern accent: labneh under poached eggs, "
        "za’atar on smashed avocado, beetroot hummus beside falafel, pomegranate over crisp cauliflower. "
        "Familiar plates, seasoned the way we grew up eating."
    ), True),
    # Visit.
    (VISIT, "visit.eyebrow", "Eyebrow", "Visit Us", False),
    (VISIT, "visit.title", "Headline", "Come for the coffee, stay for the vibe.", False),
    (VISIT, "visit.getting_here_title", "Getting here · title", "Getting Here", False),
    (VISIT, "visit.getting_here", "Getting here · text", (
        "Street parking along Fosters Rd, with the Lightsview shopping precinct next door. Walk-ins welcome; "
        "larger groups are better booked ahead."
    ), True),
    # Book.
    (BOOK, "book.eyebrow", "Eyebrow", "Book a Table", False),
    (BOOK, "book.title", "Headline", "Keep a seat for you.", False),
    (BOOK, "book.intro", "Intro", "Join us in Lightsview for breakfast, brunch, lunch, coffee or a drink.", False),
    (BOOK, "book.sub_intro", "Second line", "Choose your preferred date and time and send us your reservation request.", False),
    (BOOK, "book.submit_label", "Send button", "Request a Table", False),
    # News.
    (NEWS, "news.eyebrow", "Eyebrow", "Lumi News", False),
    (NEWS, "news.title", "Headline", "What’s brewing on the lane.", False),
    (NEWS, "news.intro", "Intro", "New dishes, events, offers and stories from the coffee house.", False),
    (NEWS, "news.empty", "Text when there are no posts", "No news just yet. Check back soon.", False),
    # Coffee Club page (/loyalty/): the section that explains the programme set in Website → Loyalty programme.
    (REWARDS, "rewards.eyebrow", "Programme section · eyebrow", "How it works", False),
    (REWARDS, "rewards.title", "Programme section · headline", "Every visit counts.", False),
    (REWARDS, "rewards.intro", "Programme section · intro", "Collect a stamp each visit and we’ll treat you on us.", False),
    (REWARDS, "rewards.inactive", "Text when the programme is off", "Our loyalty programme is taking a short break. Ask the team in store.", False),
    # Venue details shown in the footer and on the Visit page.
    (VENUE, "venue.phone", "Phone number", "0405 555 442", False),
    (VENUE, "venue.address1", "Address · line 1", "Shop 9, 163/169 Fosters Rd,", False),
    (VENUE, "venue.address2", "Address · line 2", "Lightsview SA 5085", False),
    (VENUE, "venue.hours1.label", "Opening hours · row 1 days", "Monday to Saturday", False),
    (VENUE, "venue.hours1.time", "Opening hours · row 1 times", "7:00am to 4:00pm", False),
    (VENUE, "venue.hours2.label", "Opening hours · row 2 days", "Sunday", False),
    (VENUE, "venue.hours2.time", "Opening hours · row 2 times", "8:00am to 4:00pm", False),
)

HELP = {
    "venue.phone": "Written as guests should see it, e.g. 0405 555 442. The call link is made from the digits.",
    "venue.hours1.time": "Shown as written. Google's opening hours come from the website code, so tell the developer too.",
    "venue.hours2.time": "Shown as written. Google's opening hours come from the website code, so tell the developer too.",
}
