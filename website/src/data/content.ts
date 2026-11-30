// Page copy. Every string can be changed in Django admin (Admin → Website → Page text); the text
// written here is the original wording and the fallback when the admin leaves a field blank.
import { paragraphs, t } from './siteContent';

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
  hoursLine: t('mega.hours_line', 'Seven till four, every day'),
  fullMenuLabel: t('mega.full_menu_label', 'See the full menu'),
};

const fact = (n: 1 | 2 | 3, term: string, title: string, text: string) => ({
  term: t(`about.fact${n}.term`, term),
  title: t(`about.fact${n}.title`, title),
  text: t(`about.fact${n}.text`, text),
});

export const ABOUT = {
  eyebrow: t('about.eyebrow', 'Our Story'),
  title: t('about.title', 'A coffee house with a long table.'),
  columns: [
    paragraphs('about.column1', [
      'Lumi Lane is a modern Australian coffee house and bar in Lightsview, built around long brunches, good coffee and the kind of table you don’t rush to leave.',
      'The kitchen cooks Australian brunch with a Middle Eastern accent: labneh under poached eggs, za’atar on smashed avocado, beetroot hummus beside falafel, pomegranate over crisp cauliflower. Familiar plates, seasoned the way we grew up eating.',
    ]),
    paragraphs('about.column2', [
      'Coffee is the constant. Espresso from open, long blacks through the morning, matcha and iced everything when Adelaide turns warm.',
      'By afternoon the room shifts. South Australian wine by the glass, a short cocktail list, and small plates that carry the day into evening.',
    ]),
  ],
  quote: t('about.quote', '“Modern Australian, seasoned Middle Eastern, open from seven.”'),
  facts: [
    fact(1, 'Since', 'Lightsview, SA', 'A neighbourhood room on Fosters Rd.'),
    fact(2, 'Kitchen', 'All-day brunch', 'Seven till four, every day of the week.'),
    fact(3, 'Bar', 'SA wine & cocktails', 'Adelaide Hills, Barossa, McLaren Vale.'),
  ],
  ctaLabel: t('about.cta_label', 'See the menu'),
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
  eyebrow: t('rewards.eyebrow', 'Lumi Rewards'),
  title: t('rewards.title', 'Every visit counts.'),
  intro: t('rewards.intro', 'Collect a stamp each visit and we’ll treat you on us.'),
  inactive: t('rewards.inactive', 'Our loyalty programme is taking a short break. Ask the team in store.'),
};

export const FOOTER = {
  tagline: [t('footer.tagline1', 'Modern Australian'), t('footer.tagline2', 'Coffee House & Bar')] as [string, string],
};
