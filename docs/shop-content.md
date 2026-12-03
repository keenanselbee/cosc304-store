# Shop content

Gruk's Glorious Gear is a cartoon fantasy shop selling war axes, potions and equipment for elf ears. This document records the implemented shop content alongside unused copy and early image ideas.

The shop identity, catalogue, product subtext and speech-bubble pool below are implemented. Draft copy and early image directions are labelled separately; `gruk/database/seed.py` is the source of truth for initial product data. See [architecture](architecture.md#database-and-transactions) for setup conventions.

## Shop Identity

| Element | Copy |
|---|---|
| Shop name | Gruk's Glorious Gear |
| Shopkeeper | Gruk Bargaintusk |
| Tagline | Sharp axes. Strong potions. No refunds. |
| Welcome heading | Gruk's Glorious Gear |
| Hanging iron sign | ELF EARS ONLY in gold lettering, followed by the bloody purple ear icon |
| Default speech bubble | Gruk is all ears, financially speaking. |
| Footer line | Gruk's Glorious Gear. Proudly counting ears since breakfast. |

### Unused welcome copy

- Heading: Gear up with Gruk
- Text: War axes, sturdy armour and potions of mostly known origin. Browse Gruk's finest supplies before your next questionable adventure.
- Button: Browse Gear

## Meet Gruk

Gruk is a broad green orc with two large tusks, one nicked eyebrow and a worn leather merchant's apron. He stands behind a wooden counter with an axe on display and a few colourful potion bottles nearby. His expression is a confident grin: he is delighted that someone has finally come to appreciate his stock.

He is proud, practical and a little too enthusiastic about axes. He understands selling better than spelling and is suspicious of anything described as delicate. He insists that dents are evidence of quality testing. He remembers repeat customers because repeat customers are good for business.

The shop uses its selected static orc illustration. The auction uses separate
registered poses with the same character identity; see the [auction plan](auction-plan.md).

### Gruk's voice

- Short sentences and occasional missing words, while remaining easy to read.
- Refers to himself as Gruk rather than using I.
- Confident about equipment, less certain about potion ingredients.
- Jokes about his stock and salesmanship more often than the customer.
- Show one short quote at a time. The shop welcome bubble rotates through quotes; other page and event quotes stay fixed.
- Navigation, form labels and error explanations use ordinary clear English.
- Product descriptions are flavour text, not promises of game mechanics.

## Current Catalogue

Eight current products across three categories. Prices are per item in elf ears. Product IDs 1-8 follow the order below. `gruk/database/seed.py` defines the initial catalogue, past stock and sample orders; existing database edits are preserved at startup.

| Product | Category | Price | Description |
|---|---|---:|---|
| Gruk's Slightly Used War Axe | Weapons | 40 | A sturdy iron axe with a wrapped handle and a few stories in the blade. Previous owner no longer needs it. |
| The Bigger Argument | Weapons | 75 | A heavy double-headed war axe for when the smaller axe fails to make your point. Requires both hands and considerable confidence. |
| Politely Dented Shield | Armour | 30 | A round wooden shield with an iron rim. Every dent is proof it was standing between someone and a problem. |
| Helmet of Almost Wisdom | Armour | 25 | A solid iron helmet that protects your head while you continue making the same decisions. |
| Boots of Strategic Retreat | Armour | 20 | Thick leather boots for long journeys and sudden changes of plan. Gruk calls it tactical walking. |
| Suspicious Red Potion | Potions | 10 | A corked bottle of bright red liquid labelled HEALTH in very confident handwriting. Probably health. Definitely red. |
| Blue Thinking Juice | Potions | 15 | A blue potion favoured by spellcasters. Gruk tried some once. Had two thoughts. Did not enjoy it. |
| Bottled Bad Idea | Potions | 12 | A fizzy green potion with a crooked warning label. For adventurers who believe reading instructions ruins the surprise. |

### Past Stock and Sample Orders

The storefront shows the eight products above. Fresh sample data also includes past-stock products without artwork or storefront cards, retaining useful order-history examples. Existing databases preserve their product IDs and order relationships.

Fresh sample orders use whole-number elf-ear prices and matching totals. On fresh data, order 1 demonstrates successful shipping and order 3 demonstrates insufficient stock. Existing purchases retain their saved prices; startup never reprices history.

### Proposed return of historical stock

The current database and seed catalogue agree: IDs 9–29 are 21 products with no
file or database artwork. Return these existing records to the shop after their
artwork and copy are ready, giving 29 shop products. This is a plan, not an applied
catalogue change. Keep the eight existing products and their artwork intact.

Use five categories: **Weapons**, **Armour**, **Potions**, **Adventuring Gear**, and
**Magic & Curios**. The last two are new. Past Stock remains an internal retirement
category, not a customer-facing shelf. Category labels describe the products;
"historical" describes their order history, not a separate kind of merchandise.

| ID | Returning item | Ears | Proposed category | Artwork direction |
|---|---|---|---|---|
| 9 | Goblin Pocket Hammer | 18 | Adventuring Gear | Stubby battered hammer, chunky iron head, short wrapped grip |
| 10 | Rusty Throwing Knife | 15 | Weapons | Nicked rusty blade, leather grip, complete silhouette |
| 11 | Apprentice's Bent Wand | 22 | Magic & Curios | Crooked wooden wand, patched handle, tiny errant spark |
| 12 | Moth-Eaten Mage Robe | 24 | Armour | Empty purple robe with visible moth holes and rough patches |
| 13 | Secondhand Chainmail | 28 | Armour | Sagging iron mail shirt, mismatched repair rings |
| 14 | Goblin Lockpick Set | 9 | Adventuring Gear | A few bent picks in an open rolled leather pouch |
| 15 | Dragonproof Mittens | 16 | Armour | Oversized padded leather mittens, scorch marks, heavy stitching |
| 16 | Wobbly Spear | 25 | Weapons | Slightly bowed shaft, crooked metal point, full shaft visible |
| 17 | Spare Troll Tooth | 7 | Magic & Curios | One oversized chipped tooth with greenish root |
| 18 | Cracked Crystal Ball | 30 | Magic & Curios | Fractured violet crystal ball in a squat brass stand |
| 19 | Gruk's Sharpening Stone | 6 | Adventuring Gear | Grooved whetstone in a battered wooden cradle |
| 20 | Suspiciously Strong Rope | 12 | Adventuring Gear | Thick coiled rope, oversized knot, clearly visible fibres |
| 21 | Dungeon Bedroll | 14 | Adventuring Gear | Rolled patched blanket, two broad leather straps |
| 22 | Potion of Loud Snoring | 8 | Potions | Squat lavender bottle, cork and sleeping-face symbol |
| 23 | Ogre-Sized Mug | 10 | Adventuring Gear | Huge dented tankard with an oversized handle |
| 24 | Slightly Cursed Compass | 19 | Magic & Curios | Crooked brass compass, odd green needle, subtle ominous glow |
| 25 | Goblin Lantern | 17 | Adventuring Gear | Dented iron lantern, warm flame, mismatched glass panes |
| 26 | Emergency Smoke Flask | 11 | Potions | Stoppered grey flask, smoke-swirl symbol, restrained smoke wisp |
| 27 | Rusty Bear Trap | 21 | Adventuring Gear | Cartoon rusty trap, blunt exaggerated teeth and coiled chain |
| 28 | Lucky Bone Charm | 4 | Magic & Curios | Small carved bone pendant on frayed cord |
| 29 | Almost Eternal Torch | 8 | Adventuring Gear | Rag-wrapped torch with a stubborn small amber flame |

**Artwork sequence:** start with the knife, robe, and crystal ball as a pilot for
metal, cloth, and magic. Use the existing shop axe, boots, potion, and Gruk images
as visual references: warm painted highlights, bold readable outlines, worn
materials, transparent backgrounds, complete silhouettes, consistent object scale,
and no generated labels or surrounding scene. Match the shop rather than the
auction's dramatic stage lighting. Review those three together before producing
the remaining 18 standalone PNGs in small batches. Record prompts and visual
checks in the lab asset log; inspect at card and 84-pixel Loot sizes.

Preserve the product page's two-image presentation: each returning item ultimately
gets a matching Gruk demonstration image as well (21 item PNGs plus 21 Gruk views).
Reuse each item's approved PNG as the reference when generating its demonstration
so shape, colour, and wear agree. Keep the existing URL/BLOB image examples for the
course; individual new pairs can be reviewed before their records are activated.
Do not require generated text inside artwork: names, descriptions, prices, and
Gruk's one-line pitches remain editable HTML/data.

**Content preparation:** retain the current names and proposed prices above;
replace the generic retired-stock description with a short description and one
Gruk line per item. Prepare a small shop-specific manifest with stable product ID,
expected existing name, category, description, price proposal, item path, and Gruk
image path. The existing importer is auction-specific: extend that simple explicit
import pattern for shop content, rather than mixing product and auction tables.

**SQL handoff for Keenan:** resolve/create the two category records, validate the
manifest and all files, then update the existing product rows by ID with expected
name checks in a short transaction. Update category, descriptions, image URL, and
image BLOB; preserve IDs, order lines, saved order prices, shipments, and existing
inventory. Do not reset or reseed the database, recreate products, or change
historical totals. Preserve current prices unless an explicit price update is
selected. Plan a separate explicit stock allocation for newly offered items;
many historical products have no inventory row, and artwork imports must never
silently replenish stock. Keep fresh seed data consistent after the import works.
This is content DML, not a schema migration or a new migration framework.

**Shop integration:** define the five sellable categories once and use them in
search validation, category buttons, add-to-cart eligibility, and checkout's SQL
revalidation. All four currently assume only three categories. Update product-page
retirement messaging, allow category buttons to wrap, and use bounded pagination
(12 cards per page) with search/category preserved across pages. Recheck old-order
totals and thumbnails, all five filters, purchase eligibility, both image sources,
and the existing successful/failed-shipment demo cases in a disposable database.
Keep the exceptional auction catalogue separate; this expansion covers shop
products 1–29 and does not make auction prizes ordinary shop purchases.

Loot retains small item previews without raw-image download controls. Ownership
deeds remain downloadable for supported auction awards.

### Draft category introductions

| Category | Short introduction |
|---|---|
| Weapons | For problems that stand too close. |
| Armour | Put something sturdy between you and your decisions. |
| Potions | Colourful solutions. Read label. If label exists. |

## Page and Event Quotes

This copy bank includes both used and unused page/event lines; it is not a list of implemented messages. The shop welcome line appears before the shuffled idle quote cycle. Explicit dialogue and transaction feedback take precedence; other page and event lines stay fixed.

| Location or event | Gruk's line |
|---|---|
| Shop welcome | Gruk is all ears, financially speaking. |
| Product details | Use the item-specific line below; other products keep the general fallback |
| Empty cart | Nothing? You fighting dragon with manners? |
| Cart with items | Good pile. Could be bigger pile. |
| Checkout | Count gear. Count ears. Then we do business. |
| Successful order | Good choice. Gruk almost kept that one. |
| Login page | Gruk knows faces. Website wants password. |
| Customer page | Ah, returning customer. Gruk likes those. |
| Logout | Come back with more ears. Or just more ears. |
| No search results | Gruk checked shelves. Even the suspicious shelf. |
| Product not found | Gruk cannot find that one. Might have sold it. Might be sitting on it. |
| Sales report | Gruk calls this counting. Accountant calls it reporting. |
| Successful shipment | All packed. Gruk used the good crate. |
| Insufficient inventory | Not enough gear. Gruk refuses to ship half an adventure. |

### Product Detail Subtext

These fixed lines appear below Continue Shopping on each current product page. The displayed copy is kept in `views/product.html`.

| Product | Gruk's line |
|---|---|
| Slightly Used War Axe | Previous owner said over his dead body. Gruk respects a deal. |
| The Bigger Argument | Gruk tried using words. This has better reach. |
| Politely Dented Shield | Gruk calls those dents proof it works. |
| Helmet of Almost Wisdom | Gruk wears this before thinking. Just in case. |
| Boots of Strategic Retreat | Gruk never runs from trouble. Gruk runs toward being elsewhere. |
| Suspicious Red Potion | Gruk tried a sip. Eyebrows should grow back. |
| Blue Thinking Juice | Gruk had two thoughts after drinking this. Both were about axes. |
| Bottled Bad Idea | Gruk cannot remember making this. Label suggests that is normal. |

Other products use: Gruk would use this himself. But Gruk would rather sell it.

### Spare lines

These lines form the shop speech-bubble pool after the default welcome quote. The implemented list and item hover pitches are in `static/js/gruk.js`.

- "You bring ears. Gruk brings gear. Good arrangement."
- "Browse all you want. Touch cursed shelf at own risk."
- "That dent? Premium dent."
- "Sharp end goes away from customer. Usually."
- "Gruk tested the shield. Wall lost."
- "No haggling. Gruk already argued with price tag."

## Clear Messages Alongside the Jokes

These are draft wording examples. The routes retain their actual functional messages. The functional message appears first; a Gruk quote may follow as a separate sentence or short line.

| Situation | Functional message |
|---|---|
| Login required | Please log in to view this page. |
| Invalid credentials | User ID or password is incorrect. |
| Missing customer record | Customer information could not be found for this account. |
| Empty cart at checkout | Your cart is empty. Add an item before checking out. |
| No matching products | No products matched your search. Try another name or category. |
| Missing product | This product could not be found. Return to the shop to browse available gear. |
| Successful order | Order placed successfully. Your order number is {order_id}. |
| Failed order | Your order could not be placed. Your cart has been kept. |
| Successful shipment | Shipment completed for order {order_id}. Inventory has been updated. |
| Insufficient stock after rollback | Shipment cancelled: not enough {product_name} in warehouse 1. No shipment was created and inventory was not changed. |

Placeholders represent values supplied by the application. Only display success or rollback claims after the corresponding database operation has actually succeeded.

## Currency and Labels

- Display each price as a number followed by the bloody purple ear icon in a 32 px box. Use `elf ear` or `elf ears` in accessible labels and plain-text fallbacks rather than a dollar sign.
- Use whole-number prices for the themed catalogue. Preserve accurate decimal values if existing data contains fractions; do not silently round stored order amounts for the theme.
- Use `Price`, `Quantity` and `Total` as the standard shopping labels.
- Keep `Shop`, `Auction`, `Cart`, `Loot`, `Checkout`, `My Account`, `Admin`, `Login` and `Logout` easy to identify. Sales Report is an administrator feature.
- Use `Add to Cart` and `Continue Shopping` on product pages.
- Use plain hyphens (`-`), not em or en dashes, in popup labels and status copy.
- Shop prices use fictional elf ears without a shop wallet. Auction participation
  has a separate SQL event balance; combat and item statistics remain flavour text.

## Image Notes

Use the same simple cartoon style for all products: chunky outlines, readable silhouettes, warm highlights and a plain or transparent background. Keep the illustrations clear at small sizes.

The table below records early image ideas. Selected source images take precedence, including the final helmet without a crest.

| Asset | Early image direction |
|---|---|
| Gruk | Green orc merchant with large tusks, leather apron and an eager grin behind a wooden counter |
| Slightly Used War Axe | Single iron axe head with a small nick and a brown wrapped handle |
| The Bigger Argument | Oversized double-headed axe with a thick wooden handle |
| Politely Dented Shield | Round wooden shield with iron rim and one obvious dent in the centre boss |
| Helmet of Almost Wisdom | Squat iron helmet with a crooked crest |
| Boots of Strategic Retreat | Heavy brown boots with oversized buckles |
| Suspicious Red Potion | Round red bottle with a cork and a simple health symbol |
| Blue Thinking Juice | Tall blue bottle with a small star symbol |
| Bottled Bad Idea | Uneven green bottle with bubbles and a warning symbol |
| Currency icon | Purple pointed cartoon ear with crimson blood, readable at 32 px; use a larger version on the hanging sign |

The selected artwork provides two images per product: a standalone item for URL-based display and a smaller Gruk demonstration for database-backed display. The welcome scene uses its own static Gruk illustration. The two storage methods do not require different artwork, but the selected pair makes the product page more useful and playful.

## Maintaining the Content

### Generated assets

| Asset | File | Intended use |
|---|---|---|
| Gruk | `static/images/gruk.png` | Transparent character illustration for the welcome banner |
| Wood texture | `static/images/wood-background.png` | Warm dark timber background for the page and navigation |
| Parchment texture | `static/images/parchment-background.png` | Light background for content panels and product cards |
| Clean elf ear | `assets/design/references/elf-ear.png` | Transparent design source without blood; not served publicly |
| Bloody elf ear | `static/images/elf-ear-bloody.png` | Currency icon beside prices and on the wooden sign |
| Shop interior | `static/images/shop-interior.png` | Cluttered weapons-and-potions background behind the welcome Gruk |
| Timber post | `static/images/timber-post.png` | Side posts and rotated horizontal panel rails |
| Counter plank | `static/images/counter-plank.png` | Shop counter beneath Gruk's hand and elbow |
| Header slab | `static/images/header-slab.png` | Wooden background behind navigation |
| Hanging sign | `static/images/hanging-sign-lettered.png` | Current shop sign with integrated lettering and chains |
| Eight product pairs | `static/images/products/` | Full-resolution selected item sources and matching `-gruk` demonstration images |

These assets were generated with OpenAI's built-in image generation tool using the selected visual references. Retained prompts and summaries of earlier edits are recorded in [Lab 8 Asset Prompts](lab8-asset-prompts.json); the iron-sign revision and auction assets are in [Lab 10 Asset Prompts](lab10-asset-prompts.json), with a general credit in [Provenance](PROVENANCE.md). Runtime assets above are used in the frontend; the clean ear remains a design source. Earlier image directions are creative drafts; selected source images take precedence for visual details.

This file holds current content, labelled draft ideas, reusable quotes and image notes. `gruk/database/seed.py` defines initial product names, descriptions and prices; existing database edits are preserved at startup. Unused ideas remain here.

Draft prepared with ChatGPT during the Lab 8 planning conversation. Include the conversation link in the project's source documentation when available.
