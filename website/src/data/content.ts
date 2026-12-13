// Page copy. Every string can be changed in Django admin (Admin → Website → Website content); the text
// written here is the original wording and the fallback when the admin leaves a field blank.
// A new line also needs its place in backend/content/pages.py; a backend test compares the two.
import { t } from './siteContent';

type DishImage = 'coffee' | 'choco' | 'food' | 'mezze' | 'burger';

const dish = (image: DishImage, alt: string, lines: [string, string]) => ({
  image,
  alt,
  lines: [t(`home.${image}.line1`, lines[0]), t(`home.${image}.line2`, lines[1])] as [string, string],
});

export const HERO = {
  eyebrow: t('home.eyebrow', 'Brewed & Baked Fresh Daily'),
  /** Same order as the original markup = the cycle order. */
  dishes: [
    dish('coffee', 'Latte with leaf art, seen from above', ['Espresso. Milk.', 'Crema. Long Blacks.']),
    dish('choco', 'Hot chocolate topped with marshmallows, seen from above', ['Cocoa. Milk.', 'Marshmallow. Warmth.']),
    dish('food', 'Scrambled eggs on sourdough with roasted tomatoes, seen from above', [
      'Eggs. Sourdough.',
      'Tomato. Chilli Jam.',
    ]),
    dish('mezze', 'Mezze board with hummus, beetroot dip, olives and pita', ['Hummus. Pita.', 'Olives. Beetroot.']),
    dish('burger', 'Loaded brioche burger with bacon, egg and cheese', ['Bacon. Egg.', 'Cheese. Brioche.']),
  ] as const,
};

export const HOME = {
  storyTitle: [t('home.story.title1', 'A coffee house'), t('home.story.title2', 'with a long table.')] as const,
  story: t(
    'home.story.text',
    'In Lightsview, we serve specialty coffee and all-day Australian brunch with a Middle Eastern accent.',
  ),
  storyLink: t('home.story.link', 'Read our story'),
  bookLine: t('home.link.book', 'Plan breakfast, brunch or a drink at our Lightsview coffee house.'),
  clubLine: t('home.link.club', "Eight coffees, the next one's on us. A proposed programme."),
};

export const MENU_PAGE = {
  eyebrow: t('menu.eyebrow', 'Our Menu'),
  title: t('menu.title', 'Brunch, coffee & everything in between.'),
  intro: t('menu.intro', 'All-day favourites, coffee, bowls and evening pours.'),
  ctaTitle: t('menu.cta_title', 'Stay a little longer.'),
  ctaText: t('menu.cta_text', 'Found something you like?'),
  ctaLabel: t('menu.cta_label', 'Book a Table'),
};

export const MEGA = {
  eyebrow: t('mega.eyebrow', 'Our Menu'),
  title: t('mega.title', 'Four ways to spend the day.'),
  hoursLine: t('mega.hours_line', 'Seven till four; eight on Sundays.'),
  fullMenuLabel: t('mega.full_menu_label', 'See the full menu'),
};

const dayLine = (key: string, label: string, lines: [string, string]) => ({
  label: t(`about.${key}.label`, label),
  lines: [t(`about.${key}.line1`, lines[0]), t(`about.${key}.line2`, lines[1])] as const,
});

export const ABOUT = {
  /** Set in small letter-spaced caps; written in sentence case for screen readers. */
  eyebrow: t('about.eyebrow', 'Lumi Lane · Lightsview, SA'),
  /** The headline, one entry per line; read as one sentence with a space between the lines. */
  title: [t('about.title1', 'A coffee house'), t('about.title2', 'with a long table.')] as const,
  intro: t(
    'about.intro',
    'Lumi Lane is a modern Australian coffee house and bar in Lightsview, built around long brunches, good coffee and the kind of table you don’t rush to leave.',
  ),
  storyLabel: t('about.story_label', 'Our story'),
  storyLine: t('about.story_line', 'Good coffee. Long lunches. Always room for one more.'),
  lifeLabel: t('about.life_label', 'Life at Lumi Lane'),
  dayTitle: t('about.day_title', 'From seven till four'),
  dayText: t(
    'about.day_text',
    'Start with an espresso, settle in for brunch or stay for a glass of South Australian wine and a few plates to share.',
  ),
  gallery: {
    scroll: dayLine('scroll', 'From the kitchen', ['Warm cinnamon scrolls.', 'Soft serve on the side.']),
    mezze: dayLine('mezze', 'For the table', ['A little of everything.', 'Plenty to share.']),
    dessert: dayLine('dessert', 'Something sweet', ['Chocolate cupcake.', 'Dark chocolate shards.']),
  },
  day: [
    dayLine('coffee', 'Coffee', ['Espresso from open,', 'long blacks through the morning.']),
    dayLine('kitchen', 'Kitchen', ['All-day brunch,', 'seven till four; eight on Sundays.']),
    dayLine('bar', 'Bar', ['South Australian wine by the glass,', 'a short cocktail list and small plates.']),
  ] as const,
  kitchenTitle: t('about.kitchen_title', 'Modern Australian, seasoned Middle Eastern.'),
  kitchen: t(
    'about.kitchen',
    'The kitchen cooks Australian brunch with a Middle Eastern accent: labneh under poached eggs, za’atar on smashed avocado, beetroot hummus beside falafel, pomegranate over crisp cauliflower. Familiar plates, seasoned the way we grew up eating.',
  ),
  neighbourhoodTitle: t('about.neighbourhood_title', 'A place to stay a little longer.'),
  neighbourhood: t(
    'about.neighbourhood',
    'We’re on Fosters Road in Lightsview. Drop by for a coffee, meet someone for brunch or bring the whole table together for an occasion.',
  ),
};

export const VISIT = {
  eyebrow: t('visit.eyebrow', 'Visit Us'),
  title: t('visit.title', 'Come for the coffee, stay for the vibe.'),
  storefrontAlt: 'The Lumi Lane shopfront on Fosters Rd, sign above open glass frontage with tables inside',
  gettingHereTitle: t('visit.getting_here_title', 'Getting Here'),
  gettingHere: t(
    'visit.getting_here',
    'Street parking along Fosters Rd, with the Lightsview shopping precinct next door. Walk-ins welcome; larger groups are better booked ahead.',
  ),
};

export const BOOK = {
  eyebrow: t('book.eyebrow', 'Book a Table'),
  title: t('book.title', 'Keep a seat for you.'),
  intro: t('book.intro', 'Join us in Lightsview for breakfast, brunch, lunch, coffee or a drink.'),
  subIntro: t('book.sub_intro', 'Choose your preferred date and time and send us your reservation request.'),
  submitLabel: t('book.submit_label', 'Request a Table'),
};

export const NEWS_PAGE = {
  eyebrow: t('news.eyebrow', 'Lumi News'),
  title: t('news.title', 'What’s brewing on the lane.'),
  intro: t('news.intro', 'New dishes, events, offers and stories from the coffee house.'),
  empty: t('news.empty', 'No news just yet. Check back soon.'),
};

export const REWARDS_PAGE = {
  eyebrow: t('rewards.eyebrow', 'How it works'),
  title: t('rewards.title', 'Every visit counts.'),
  intro: t('rewards.intro', 'Collect a stamp each visit and we’ll treat you on us.'),
  inactive: t('rewards.inactive', 'Our loyalty programme is taking a short break. Ask the team in store.'),
};
