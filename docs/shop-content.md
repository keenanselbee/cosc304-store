# Shop content

Gruk's Glorious Gear is a cartoon fantasy shop selling war axes, potions and equipment for elf ears. This document records the implemented shop content alongside unused copy and early image ideas.

The shop identity, catalogue, product subtext and speech-bubble pool below are implemented. Draft copy and early image directions are labelled separately; `gruk/database/seed.py` is the source of truth for initial product data. See [architecture](architecture.md#database-and-transactions) for setup conventions.

## Shop Identity

The shop grid follows the filter order: Weapons, Armour, Potions, Adventuring
Gear, then Magic & Curios. Within Armour, the order is shield, helmet, chainmail,
mittens, then boots. Potions run red potion, blue thinking juice, loud snoring,
then bottled bad idea. Lockpicks precede the lantern; the crystal ball precedes
the compass. The grid stays continuous across categories. Search and category
filters preserve this display order, and aftermath stock uses the same order.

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

### Shared UI trim

The shared UI trim uses aged gold: substantial popup frames, slimmer action-button
edges and fine trim on character choices, categories and utility panels. Green,
parchment and rust-red action colours still distinguish their roles. Inputs and
product cards keep simple borders; timber, iron and deed artwork retain their
existing frames. The generated frame source and prompts are in
`assets/design/gold-trim/`; the browser reuses one small lossless WebP.

## Meet Gruk

Gruk is a broad green orc with two large tusks, one nicked eyebrow and a worn leather merchant's apron. He stands behind a wooden counter with an axe on display and a few colourful potion bottles nearby. His expression is a confident grin: he is delighted that someone has finally come to appreciate his stock.

He is proud, practical and a little too enthusiastic about axes. He understands selling better than spelling and is suspicious of anything described as delicate. He insists that dents are evidence of quality testing. He remembers repeat customers because repeat customers are good for business.

The shop uses its selected static orc illustration. The auction uses separate
registered poses with the same character identity; see the [auction plan](auction-plan.md).

### Gruk's voice

The storefront voices its chatter, product pitches, deliberate replies and auction
entrance conversation using the same approved Delay Orc bank as auction Gruk.
This is caption-matched expressive gibberish, including dynamically supplied public
names, synthesized locally with no speech API. The existing sound button mutes it.

- Short sentences and occasional missing words, while remaining easy to read.
- Refers to himself as Gruk rather than using I.
- Confident about equipment, less certain about potion ingredients.
- Jokes about his stock and salesmanship more often than the customer.
- Show one short quote at a time. The shop welcome bubble rotates through quotes; other page and event quotes stay fixed.
- Navigation, form labels and error explanations use ordinary clear English.

### Shop conversations

The main menu keeps **Show me the good stuff** first, followed by equipment,
elves, the shop, and **Just browsing**. Engraved-gold SVG icons sit to the left in
matching slots. The locked auction doorway identifies the secret entrance;
the text stays still at the shared font size, with an unlocked gold padlock on its
right pulsing gently from 100% to 115%. The padlock is hidden once that account
has auction access, including an unlock during the current visit. Reduced motion
keeps the padlock still. The browser favicon uses the approved Gruk grin artwork.

Equipment offers weapons, protection and potions. The elf story offers the
insult, discount and forgiveness follow-ups. The shop story covers Gruk's trade,
stock, suspicious shelves and a route to the back room. Twelve short replies
and their follow-up links live in the `conversations` table in
`static/js/gruk.js`; **Something else...** returns to the main menu and
**Back to products** ends the conversation. Each reply uses the existing speech
bubble, caption-matched voice and mute behavior. These ordinary branches only
change the local view; the back-room choices invoke the existing protected
auction entrance. No conversation progress, rewards or trust are saved in SQL.
- Product descriptions are flavour text, not promises of game mechanics.

## Current Catalogue

Fifteen current products across five categories. Prices are per item in elf ears. The original product IDs 1-8 follow the order below; seven additions are listed next. `gruk/database/seed.py` defines the initial catalogue, past stock and sample orders; existing database edits are preserved at startup.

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

### Selected additions and historical artwork

The selected Desktop integration plan is implemented: IDs **13, 14, 15, 18, 22,
24 and 25** join IDs 1-8. The other fourteen records remain **Past Stock**. The
five sellable categories are Weapons, Armour, Potions, Adventuring Gear, and
Magic & Curios. Past Stock has no storefront filter or purchase action.

| ID | Added product | Category | Seed ears | Description | Gruk's pitch |
|---|---|---|---:|---|---|
| 13 | Secondhand Chainmail | Armour | 28 | A patched chainmail shirt with mismatched rings and a reassuring amount of weight. Previous dents included. | Already broken in. Mostly by arrows. |
| 14 | Goblin Lockpick Set | Adventuring Gear | 9 | Five bent lockpicks in a battered leather roll. For doors whose owners have misplaced their generosity. | Opens doors. Gruk usually uses shoulder. This quieter. |
| 15 | Dragonproof Mittens | Armour | 16 | Thick leather mittens with heavy stitching and a history of brief encounters with fire. Dragon not included. | Dragonproof name. Gruk recommends testing with smaller fire. |
| 18 | Cracked Crystal Ball | Magic & Curios | 30 | A violet crystal ball with a branching crack and a sturdy brass stand. Forecasts may arrive in pieces. | Future still visible. Just in several directions. |
| 22 | Potion of Loud Snoring | Potions | 8 | A corked lavender potion for deep sleep and extremely public dreaming. Best taken far from watch duty. | You sleep. Whole camp knows. Excellent communication. |
| 24 | Slightly Cursed Compass | Magic & Curios | 19 | A crooked brass compass whose green needle has strong opinions about where you should go. Rarely north. | Always points somewhere. Gruk calls that reliable. |
| 25 | Goblin Lantern | Adventuring Gear | 17 | A dented iron lantern with mismatched panes and a warm, stubborn flame. Repairs add character and ventilation. | Lights dark places. Also shows how dirty they are. |

Descriptions, paths and pitches live in
[shop-catalogue.json](../gruk/database/shop-catalogue.json); existing database
prices are preserved by the content import. Fresh setup uses the prices above.
The seven product pages retain both examples required for the course: a standalone
image URL and matching Gruk illustration stored as a database BLOB. Search,
category buttons, direct cart requests and checkout share the same five-category
eligibility rules. The fifteen cards fit the existing responsive grid; category
buttons wrap on narrow screens.

| Retired ID | Historical item |
|---|---|
| 9 | Goblin Pocket Hammer |
| 10 | Rusty Throwing Knife |
| 11 | Apprentice's Bent Wand |
| 12 | Moth-Eaten Mage Robe |
| 16 | Wobbly Spear |
| 17 | Spare Troll Tooth |
| 19 | Gruk's Sharpening Stone |
| 20 | Suspiciously Strong Rope |
| 21 | Dungeon Bedroll |
| 23 | Ogre-Sized Mug |
| 26 | Emergency Smoke Flask |
| 27 | Rusty Bear Trap |
| 28 | Lucky Bone Charm |
| 29 | Almost Eternal Torch |

All 21 historical records now have standalone artwork. These fourteen remain
unavailable, including through direct cart requests and old-cart checkout. Their
images appear on real owned purchase records; no orders or ownership were created
to display them. Existing owner checks and administrator thumbnail behavior stay
in effect. Loot uses small previews without raw-image download controls; supported
auction ownership deeds remain downloadable.

The 28 selected PNGs were copied unchanged from the Desktop expanded-items drafts:
21 standalone items and seven Gruk demonstrations. Original files and products
1-8 were preserved. Prompts, source filenames, hashes and visual checks are in
[the lab asset log](lab10-asset-prompts.json). The transparent artwork was inspected
at shop-card and 84-pixel history sizes.

### Catalogue import and stock

Existing stores adopt the content explicitly, with no schema migration:

```powershell
docker compose exec -T app python -m gruk.database.shop_catalogue
docker compose exec -T app python -m gruk.database.shop_catalogue --apply
```

The first command validates the full operation and rolls it back; the second
commits it. It checks all images and expected product ID/name pairs before updates.
One transaction assigns categories, descriptions, standalone paths and the seven
Gruk BLOBs. Repeat imports are safe. It preserves product IDs, current prices,
customers, orders, saved prices/totals, inventory and shipments. Fresh setup uses
the same selected content; ordinary restarts never overwrite catalogue edits.

**Stock remains separate:** the working store's seven additions have zero stock.
They can be ordered under the existing shop model, but shipping requires an
explicit stock allocation. Keenan should choose that allocation for the class demo;
importing artwork never silently replenishes inventory. Fresh sample order 1 still
demonstrates successful shipping and order 3 insufficient stock with rollback.

Rollback, repeat import, new-category checkout, retired old-cart rejection and
historical thumbnail ownership have automated coverage. This shop content work
does not implement the separate live auction bidding/settlement SQL.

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

The seven catalogue additions use their item-specific `pitch` in
`gruk/database/shop-catalogue.json`. Products without a specific line use:
Gruk would use this himself. But Gruk would rather sell it.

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
