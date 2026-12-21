# Accounts (optional)

Account rotation is an **opt-in** feature and is off by default. It does one thing: using the game's own saved-login list, it switches from one account to another and then loads that account's own task profile, training goals and material inventory into the task configuration.

It **never stores a password and never types a password or a verification code**, does not bypass the game's login flow, contacts no online service, and never records a full phone number, a full UID or the raw OCR text of the login screen.

!!! warning "Confirm this is acceptable for you first"
    Multi-account automation may conflict with the game's terms of service or its risk controls. Make sure it is acceptable for your account before enabling it; if you are unsure, leave it off.

## How an account is recognised

Each entry stores only three things that can be matched:

| Field | Meaning | Stored as |
| --- | --- | --- |
| First 3 phone digits | How the phone number starts in the saved-login list | 3 digits |
| Last 4 phone digits | How the phone number ends in the saved-login list | 4 digits |
| UID | Only readable in the open world | Masked only, e.g. `12***89` |
| Label | The name you give the account in the sidebar | Up to 32 characters |
| Profile | Written to the task's profile selection after a switch | `A` or `B` |
| Training goals | Written to the goals config after a switch (`material=amount`, comma separated) | Text, may be empty |

The first three and last four digits are enough to tell accounts apart inside one phone-number column while being far from the whole number. The UID is read only after the switch, to confirm that the game really landed on the intended account instead of someone else's save.

## Every step of a switch

1. Observe the saved-login list and find the entry matching the stored first-3/last-4 pair; stop when it is absent.
2. Click that entry, then click confirm only when the confirmation dialog names the same account.
3. In the open world, read the UID and compare it with the masked value stored on the entry.
4. Only after they match does the switch count as done, and only then are the account's profile and goals written into the task config.

Anything unexpected **stops the rotation immediately** and no further input is sent: a captcha or agreement screen, a screen that cannot be identified, an empty login list, a confirmation dialog this run did not trigger, a UID that cannot be read or does not match, or more steps than the hard cap.

## Interaction with the pending charge ledger

Rotation **cannot bypass** the pending charge records: while any charge is still unreconciled the rotation stops at the first step and asks you to reconcile it from the task settings first. A corrupt or unreadable ledger stops it just as firmly — the feature never switches accounts on top of an unclear record.

## The sidebar "Accounts" page

The new **Accounts** page in the sidebar maintains the entry table:

- Rotation only runs while **Enable account rotation** is checked; with no entries the page asks you to add one first.
- **Add** asks for the label, the first three digits, the last four digits and the UID, and only appends the entry after validation.
- **Edit** changes that account's profile and training goals; **Remove** takes it out of the list.
- **Move up** and **Move down** change the rotation order, and **Save** writes `configs/accounts.json`.
- A corrupt file is backed up as `accounts.corrupt-<time>.json` and the page reports that no account is in use, so an empty list never overwrites it.

## Limitations

- This feature is **experimental**: the saved-login list, the confirmation dialog and the world UID are verified by offline tests, and real interfaces may still need manual confirmation because of resolution and version differences.
- Only accounts already saved inside the game are supported; an account that needs a verification code cannot be switched by this feature.
- After a successful switch only keys that **already exist** in the task config are written. If the running version has no profile or training goal settings yet, that metadata stays on the entry and no new setting is created.
