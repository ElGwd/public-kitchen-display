# Kitchen 101

This guide tells you how to use the kitchen screen and the phone page.
For the installation and the settings, refer to [README.md](../README.md).

## 1. Description

### 1.1 The two parts

- The **kitchen screen** is the touch screen in the kitchen. It usually shows the dashboard.
- The **phone page** is a web page on your phone. It has four tabs: **List**, **Today**, **Recipes** and **Timers**. It opens on **List**. The gear button at the top opens the menu (refer to paragraph 3.1).

A change on one part shows on the other part in less than 10 seconds.

### 1.2 How to open the phone page

Do one of these steps:

- Open `http://kitchen.local/` on your phone.
- Scan the QR code on the kitchen screen.
- Hold your phone against the NFC sticker near the kitchen screen.

NOTE: The phone page operates only on the home Wi-Fi, or when Tailscale is on.

## 2. The kitchen screen

### 2.1 The dashboard

| Item on the dashboard | Function |
|---|---|
| Time, date and weather | Tap the weather to see the next hours and tomorrow. |
| Clock and "Today" line | The line under the date shows the events for today. After 6 pm, it also shows the first event for tomorrow. Tap the clock to open the calendar (refer to paragraph 2.8). |
| Drive times | Each tile shows the minutes to a saved place. The minutes come from Waze when Home Assistant sends them. Tap a tile to see the delays on the route. |
| Pet tiles (for example **Cats**) | Each tile shows one pet job: done (green), to do now (orange) or to do later. Tap the tile when the job is done. |
| **Notes** tiles | Each tile shows a note that is not done. Tap the tile when the job is done. |
| Bin tile | On the bin night, this tile tells you which bin to put out. |
| **Our recipes** | Tap to see all the recipe cards. |
| Shopping list | Refer to paragraph 2.5. Tap the star to show the wish list (refer to paragraph 3.4). Tap the list button to show the shopping list again. |
| **Timer** buttons | Tap **5m**, **10m**, **15m** or **30m** to start a timer. |
| QR code | Scan the code with a phone to open the phone page. The QR code goes away when the left side is full, or when the **⚙ Settings** menu is open. |
| Baby animal | The animal for this week of the pregnancy moves around the screen and stands on the tiles. Tap a tile and the animal goes to it. Tap the baby tile on the left to see the size and the due date. |
| Funnel button | Tap the funnel to show the filters for one shop or one section (refer to paragraph 2.5). |
| Sound button | This button shows only when a Bluetooth speaker is connected. Tap it to move the sound between the screen and the speaker. |
| Headline | The bottom of the screen shows a news headline. Tap the headline to see the news live, if the news has a live channel. Tap **×** to close the video. |
| **⚙ Settings** | Tap to change the language (English or Spanish) and the colours (auto, light or dark). |

### 2.2 Cook a recipe

1. Tap **Our recipes**.
2. Tap a recipe card. The screen shows the ingredients on the left and the steps on the right.
3. Get each ingredient. Tap the ingredient to put a line through it.
4. Do the step that the screen highlights.
5. Tap **Next ›** to go to the next step. Tap **‹ Back** to go to the step before.
6. If a step shows a **Start timer** button, tap the button to start a timer for that step.
7. When you complete the recipe, tap **Home** to go back to the dashboard.

NOTE: You can also send a recipe link from the phone page (refer to paragraph 3.1).

### 2.3 Add ingredients to the shopping list

- To add one ingredient, tap **+** adjacent to the ingredient.
- To add all the ingredients, tap **+ All to list**.

The kitchen screen removes the quantity. For example, "40ml soy sauce" becomes "Soy Sauce".
The kitchen screen does not add an item that is already on the list.

### 2.4 Keep a recipe from a website

1. Send the recipe link to the kitchen screen.
2. Tap **Save as card**. The recipe is now in **Our recipes**.

### 2.5 Use the shopping list on the kitchen screen

- Tap an item to put a tick on it.
- Tap **↕** to move the item to a different section of the shop.
- Tap **✕** to remove the item.
- Tap **Clear ticked items** to remove all the items that have a tick.
- A number after a name (for example "Apple × 4") is the quantity from Grocy.
- When the list shows all shops, the name of the shop shows adjacent to an item that has a shop.

**Show one shop or one section**

1. Tap the funnel button above the shopping list. The filters open.
2. To show one shop, select it in the shop list. The shop list shows only when an item has a shop.
3. The screen shows the items for that shop, and the items that have no shop.
4. To show one section, select it in the section list. This list shows only when the items are in two sections or more.
5. To show all the items again, select **All shops** and **All**.

NOTE: When a filter is set, the funnel button shows a dot.

CAUTION: **Clear ticked items** removes the items that have a tick from all shops. It also removes the items that the filter hides.

### 2.6 Timers

- A timer that is in operation shows on the screen. Tap **×** to cancel it.
- More than one timer can operate at the same time.
- When a timer stops, the screen makes a sound and flashes.

To stop the alarm:

1. Tap **Dismiss**.
2. If a video was on the screen, tap the second button to go back to the video.

### 2.7 Video and other websites

- If you send a YouTube link while the screen shows a recipe or the dashboard, the video plays in the bottom-left corner.
- The video stays in the corner when you go to a different page.
- Tap **Full screen** to open the video on YouTube.
- All other links open as web pages. Tap **⌂ Home** in the top-left corner to go back to the dashboard.
- To hear the sound in a different room, you can use other speakers (refer to paragraph 3.1).

### 2.8 The calendar

Each person has a calendar in Home Assistant. The kitchen screen shows all the calendars together. Each person has a colour.

1. Tap the clock. The calendar opens.
2. The left side shows the events for the next two weeks.
3. The right side shows the month. A dot on a day shows that a person has an event on that day. Tap a day to show the events from that day.
4. Tap **‹** or **›** to see a different month.
5. Tap **✕ Close**, or tap outside the calendar, to close it. The calendar closes after 2 minutes if nobody touches it.

To add an event (only people with a Home Assistant login can do this):

1. Open the Home Assistant app and tap **Calendar**.
2. Tap **+** (add event). Select your own calendar.
3. Type the name of the event. Set the date and the time, or set **All day**.
4. For a birthday, set **All day** and set **Repeat** to **Yearly**.
5. Tap **Save**. The kitchen screen shows the event in less than 5 minutes, or at once when somebody taps the clock.

Your phone gets a reminder for each event in your calendar: at 7 pm on the evening before, and 1 hour before an event that has a time. The birthdays and the due date from **Settings** go to all phones.

NOTE: Do not add the birthdays of the kids in Home Assistant. The kitchen screen shows the birthdays and the due date from **Settings** (refer to paragraph 3.6).

To add a calendar for a new person: in Home Assistant, go to **Settings → Devices & services → Add integration → Local Calendar** and give it the name of the person. Use the same name as the person in **Settings → People** in Home Assistant, so the reminders go to the correct phone.

## 3. The phone page

### 3.1 The Today tab

**Send a link to the kitchen screen**

1. Copy the link (a recipe, a YouTube video or a different page).
2. Paste the link in the box.
3. Tap **Show**.

To keep the link for later, tap **Save it to the wish list instead** (refer to paragraph 3.4).

NOTE: A faster procedure is **Share → Kitchen** (Android), **Share → Home Assistant**, or the "Send to Kitchen" shortcut (iPhone).

**The bar that shows what is on the kitchen screen**

When the kitchen screen shows a video, a recipe or a different page, a dark bar shows at the top of every tab.

- Tap **−**, **⏯** or **+** to make a video quieter, play or pause it, or make it louder.
- Tap **✕** to close the video, or to show the dashboard again.

**Add a note**

1. Type the job in the **Add a note for today** box. For example, "Hang the clothes".
2. Tap **Add**. The note shows on the kitchen screen.
3. When the job is done, tap **Done**.

NOTE: A note that is not done on the same day becomes overdue.

**Pet jobs**

Each pet card (for example **Cats**) shows the jobs that are due and the jobs that are done.
When you do a job, tap its tile.

**The menu (gear button)**

- **Language** changes the language of this phone only.
- **Sound** selects where the sound comes from. It shows only when the link to the other speakers operates.
  Use the screen when you look at a video. Use the Mac when you cook and only listen.
  On the Mac speakers, the sound is later than the picture. The timer alarms always come from the kitchen screen.
- **How to** opens this guide.
- **Settings** and **Update kitchen** (master phones only). **Update kitchen** installs the latest version on the kitchen screen.

NOTE: At this time, all phones on the home Wi-Fi are master phones. Refer to README.md to change this.

### 3.2 The Timers tab

To start a timer, do one of these steps:

- Tap a quick button (**1 min** to **60 min**).
- Type a name (optional), then tap a quick button, or type the minutes in **Other: minutes** and tap **Start**.

Running timers show at the top of the tab. Tap **+1 min** to add one minute, or **✕** to stop a timer.

NOTE: The alarm sounds on the kitchen screen. It does not sound on your phone.

### 3.3 The List tab

The List tab has two lists. Tap **Shopping** or **Wish list** at the top to change between them.

**Add items**

1. Type the item in the **Add items** box. To add more than one item, put a comma between them (`milk, eggs, bread`).
2. Tap **Add**.

**Use the product search (with Grocy)**

1. Type 2 letters or more. The products that agree show below the box.
2. Tap a product to add it to the list.
3. If no product has that name, tap the button that shows **new product**. The item goes on the list, and Grocy gets a new product.

CAUTION: If you tap **Add** when the word is not complete, Grocy gets a product with the incomplete word. To correct this, remove the item from the list and delete the product in Grocy.

NOTE: A new product gets the shop Aldi (or the main shop in the settings of the kitchen). It gets a group that agrees with its section. You can change these in Grocy.

**Icons**

You can type an icon with the name (for example "Bananas 🍌"). The list keeps the icon. Grocy gets only the name. The kitchen does not add icons itself.

**Add an item that you buy frequently**

1. Tap **Buy again** below the box. The buttons open.
2. Tap the **+** button of the item. For example, **+ Milk**.

NOTE: An item gets a button after you put a tick on it and clear it one time.

**In the shop**

1. Tap each item when you put it in the trolley. The item gets a tick.
2. When you complete the shop, tap **Clear ticked items**.

**Correct the list**

- Tap **✕** to remove one item.
- Tap **↕** to move an item to a different section of the shop. The list keeps this selection for the next time.

To show one shop or one section, tap the funnel button below the box, as on the kitchen screen (refer to paragraph 2.5).

The list shows the sections in this sequence: fruit and vegetables, bakery, meat and fish, dairy and eggs, pantry, frozen, drinks, household, pets, then other sections from Grocy, then other.

NOTE: The Home Assistant app shows the same list in **To-do lists → Shopping list**. Grocy shows it in **Shopping list**. You can change the list in all these places.

### 3.4 The wish list

The wish list keeps the things that you want to buy later. Open it on the **List** tab: tap **Wish list**. On the kitchen screen, tap the star.

**Add a wish**

1. Type the name, a link (and a second link if necessary), and the price. All of them are optional, but you must give a name or a link.
2. Select the priority: **High**, **Medium** or **Low**.
3. Tap **Add**.

You can also paste a link on the **Today** tab and tap **Save it to the wish list instead**. The kitchen gets the name and the price from the shop page.

NOTE: If the shop page does not give the name or the price, the wish shows **⚑ check**. Tap **✎** and type the missing items. When you save a price, the flag goes away.

**Change the wish list**

- The list shows the wishes in groups: high priority, then medium, then low.
- Select a different priority or section in the lists adjacent to a wish.
- Tap **✎** to change the name, the links or the price. Then tap **Save**.
- Tap **✕** to remove a wish.
- Tap the funnel button to show one section only.

### 3.5 The Recipes tab

- Tap **Cook** to open a recipe card on the kitchen screen.
- Type in **Search our recipes**, or tap a meat (for example **Chicken**), to find a recipe.
- **Sent lately** shows the last links. Tap one to send it again.
- Tap **Edit** to change the title, the ingredients, the steps or the tips of a recipe card.

**Make a recipe card from a photo**

1. Tap **Photo**.
2. Take or select a maximum of 4 photos of one recipe.
3. Wait approximately one minute. The kitchen screen shows the new recipe card.

NOTE: With Grocy, a new or changed card also goes to the recipes in Grocy (refer to paragraph 5.3).

### 3.6 Settings

Tap the gear button, then **Settings → Open**. Change the items you need, then tap **Save**.
The kitchen screen shows the changes in less than 1 minute.

| Item | Function |
|---|---|
| **Home** | Type the suburb or town and tap **Search**. Tap the correct place. This sets the weather and the public holidays. |
| **People** | Add each person. Type part of the name of their phone (for example "Pixel" or "iPhone"). This shows who did a job. Set **Drive time to** to show the drive time on weekday mornings. |
| **Pets** | Add each pet and its daily jobs. Each job shows on the kitchen screen from its hour until somebody taps it. |
| **Babies and kids** | For a baby on the way, set the due date. The screen shows the size each week. For a kid, set the birthday. The screen shows a tile in the week before the birthday. The birthdays and the due date also show in the calendar. |
| **News** | Select the news for the headlines, or **Other…** to type a news feed, or **No news**. |
| **Note stickers** | Add a note that a sticker puts on the kitchen screen, for example "Empty the dishwasher". |
| **Bins** | Type the bins in the order they go out, for example "Green, Recycling". Set the bin night and a date when the first bin went out. |

NOTE: If you remove a pet job, its NFC sticker stops working.

## 4. NFC stickers

Hold your phone against a sticker.

| Sticker location | Result |
|---|---|
| Near the kitchen screen | The phone page opens. |
| Near a pet job (for example the cat food or the dog lead) | The job is recorded as done. If the job was already done, your phone tells you. |
| A note sticker (for example on the dishwasher) | Its note shows on the kitchen screen. |

To make a sticker, open **Settings** on the phone page. Each pet job and note sticker shows its sticker address
and its Home Assistant tag ID. Write the address on an NFC sticker with an NFC app, or add the tag ID in Home Assistant.

## 5. Grocy

Grocy is a separate web page for the products, the shops, the stock and the recipes. Open it at the address of the computer that has Grocy, on port 9283. Away from home, set Tailscale to on.

### 5.1 The shopping list

- The kitchen list and the Grocy shopping list are the same. A change in Grocy shows on the kitchen screen in approximately 30 seconds.
- If you change the same item in two places at the same time, the kitchen change stays.
- If the computer with Grocy is off, the kitchen list continues to operate. The lists agree again later.

### 5.2 Shops, sections and products

An item gets a shop and a section from a product that has the same name. Icons are ignored. "Carrot" and "Carrots" are different names on the shopping list.

1. In Grocy, open **Manage master data**.
2. Add a shop in **Stores**, or a section in **Product groups**.
3. Open a product. Set its **product group** and its **default store**. A product has only one default store.
4. The kitchen screen shows the change in approximately 30 seconds.

NOTE: A section that you moved with **↕** on the kitchen list stays, also when Grocy has a different group.

### 5.3 Recipes

- The kitchen copies each recipe card to Grocy. Change the card on the kitchen, not the copy in Grocy. The kitchen replaces the copy when the card changes.
- The **Ingredients** list in Grocy shows the products that the card names, with the quantity from the card.
- **Preparation** shows the method. **Also needed** shows each ingredient that has no product. When you add that product in Grocy, the kitchen connects it.
- A card with sections becomes one main recipe. Each section, but not the last one, is a separate recipe in **Included recipes**.
- The kitchen does not delete a recipe in Grocy. If you remove a card or change the name of a section, delete the old recipe in Grocy.
- A new card does not make new products.
- Examine the ingredients of a new recipe one time. A name can agree with the incorrect product, for example "coconut milk" with the product "Milk". To correct this, add the correct product.

CAUTION: Grocy can add the missing ingredients of a recipe to the shopping list. If Grocy has no stock records, it adds almost all the ingredients. Examine the list before you agree.

## 6. Voice

- **iPhone:** Say "Hey Siri, Kitchen list". Then say the item.
- **Home Assistant voice:** Say "Add eggs to my shopping list".

## 7. iPhone screen mirroring

1. Open the Control Centre.
2. Tap **Screen Mirroring**.
3. Tap **Kitchen**.

NOTE: Netflix and other paid apps show a black screen. Send the link to the kitchen screen as an alternative.

## 8. Fault isolation

| Fault | Corrective action |
|---|---|
| `kitchen.local` does not open. | Use the IP address below the QR code on the kitchen screen. |
| The message "Screen isn't ready" shows. | Wait one minute. The kitchen screen is in its start sequence. |
| The phone page does not open when you are not at home. | Connect to the home Wi-Fi, or set Tailscale to on. |
| A new function is not available. | Tap the gear button, then **Update kitchen**. |
| An item is in the incorrect section of the shop. | Tap **↕** on the item. Then select the correct section. |
| An item has no shop. | Give a product with the same name a default store in Grocy. |
| A change in Grocy does not show on the kitchen screen. | Make sure that the computer with Grocy is on. Wait 30 seconds. |
| The sound buttons do not show on the phone page. | Make sure that the computer with the speakers is on and logged in. Wait one minute, then load the page again. Only a master phone shows these buttons. |
| No sound comes from the kitchen screen. | On the phone page, tap the gear button, then **Sound → Use the screen**. |
