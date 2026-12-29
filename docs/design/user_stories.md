# User stories

Version 2, 13 December 2026. Each story names the requirements it needs ([requirements.md](requirements.md)) and acceptance criteria that can be checked on the running app or in the tests.

## Shoppers

**US1. Size from a pair I own.** As a shopper who owns jeans that fit, I want to tell the shop their size and how they feel, so that I get a size for a new style without measuring myself.
* The Find my size panel asks only for the pair owned, its size, how it fits and the look wanted.
* A request carrying `height_cm` or `weight_kg` is refused with 400.
* Needs FR1, FR2, FR3, NFR1.

**US2. Told when it is not sure.** As a shopper, I want the shop to tell me when it cannot pick one size, so that I can decide whether to order two sizes instead of trusting a guess.
* When no size holds 50% of the belief, the answer reads "not sure" and names the two closest sizes.
* The reason is given in plain words, for example that the style is too unlike the pair owned.
* Needs FR4, NFR2, NFR3.

**US3. Why this size.** As a shopper, I want to see how the answer was reached, so that I can judge whether to trust it.
* "How we worked it out" shows the starting size from the chart, the belief chart and the reasons.
* Needs FR5.

**US4. Report the fit.** As a shopper who has received the jeans, I want to say how they fitted, so that the next answer starts closer.
* After a report the belief moves by Bayes' rule and the page shows before and after.
* Sending the same report twice does not push the belief further.
* Needs FR6, NFR4.

**US5. Remember me, only if I ask.** As a returning shopper, I want the shop to remember my pair if I choose, so that I do not enter it again.
* The Remember box is unticked on a first visit.
* After ticking it, a reload shows the saved pair.
* Needs FR7.

**US6. Forget me.** As a shopper, I want to delete everything the shop holds about me, so that I stay in control of my data.
* Delete my data asks for confirmation, then removes the shopper, their pair, recommendations and fit reports.
* The deleted ID cannot be found in the database file afterwards.
* Needs FR8, NFR6.

**US7. My size in another brand.** As a shopper who knows my Levi's size, I want to know which size to buy at Mango or Next, so that I can shop at a brand I have not tried.
* My size in another brand asks for a brand, a size and how it fits, and returns a size and confidence, "not sure", or "outside this brand's chart".
* Only brands with their own published chart are offered.
* The chart figures and their sources are shown, and nothing is stored.
* Needs FR9.

**US8. Usable by everyone.** As a shopper using a keyboard or a phone, I want every part of the size tool to work for me, so that I am not shut out.
* Every control can be reached and used with the keyboard; Escape closes the panel.
* Nothing scrolls sideways at 320 pixels wide.
* Needs NFR9.

## The retailer

**US9. See whether it helps.** As the retailer's product owner, I want to know how often the tool answers and how often it abstains, so that I can judge it in a pilot.
* `GET /api/metrics` shows recommend, abstain and fit report counts and the abstention rate.
* No shopper ID, IP address or search text appears in the log or the metrics.
* Needs FR11, NFR7.

**US10. Stay within data protection law.** As the retailer's data protection officer, I want the tool to collect only what it needs and keep it no longer than needed, so that it meets UK GDPR principles.
* No body data is accepted (US1).
* Recommendations are removed after 30 days.
* The database and source code cannot be downloaded.
* Needs NFR1, NFR5, NFR6.
