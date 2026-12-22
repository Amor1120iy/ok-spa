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
| Profile | Planned profile selection to write into the task config (a placeholder today — see Limitations) | `A` or `B` |
| Training goals | Written to the goals config after a switch (`material=amount`, comma separated) | Text, may be empty |

The first three and last four digits are enough to tell accounts apart inside one phone-number column while being far from the whole number. The UID is read only after the switch, to confirm that the game really landed on the intended account instead of someone else's save.

## Every step of a switch

1. Observe the saved-login list and find the entry matching the stored first-3/last-4 pair; stop when it is absent.
2. Click that entry, then click confirm only when the confirmation dialog names the same account.
3. In the open world, read the UID and compare it with the masked value stored on the entry.
4. Only after they match does the switch count as done, and only then are the account's profile and goals written into the task config; a failed write counts as failure and stops again.

Anything unexpected **stops the rotation immediately** and that frame sends no input at all: a captcha or agreement screen, a screen that cannot be identified, an empty login list, a confirmation dialog this run did not trigger, several rows showing the same phone mask, more than one confirm button, a UID that cannot be read or does not match, or more than 24 accumulated steps. Once stopped, that frame never falls through to clicking "CLICK TO START" until you deal with it and restart the app.

## Where it runs

The rotation rides on the **Auto Login** trigger task. The login screen is a static picture polled once per second, so a switch advances one step per frame: one frame recognises the list and clicks the account, the next recognises the confirmation dialog and clicks confirm, and the following one reads the world UID to finish the check.

While the rotation runs, that task **no longer gates on the login title**: after a successful switch the screen is the open world, which has no login template, so gating on it would make the UID check unreachable. Every frame belongs to the rotation until it ends, and only then (idle or already finished waiting for the next round) does the original login click resume.

A stop is reported once and afterwards **no further input is sent** — the task also stops clicking "CLICK TO START" — so you handle the login screen yourself (restart the game or the app to try again). Only text already on the login screen is read — the phone mask (`138****5678` style), the confirm button and the bottom-left UID — and nothing is screenshotted or logged verbatim.

Editing `configs/accounts.json` (adding or removing accounts, reordering, toggling the feature) needs no restart: the task checks the file's modification time every frame and reloads when it changed.

## Interaction with the pending charge ledger

Rotation **cannot bypass** the pending charge records: while any charge is still unreconciled the rotation stops at the first step and asks you to reconcile it from the task settings first. A corrupt or unreadable ledger stops it just as firmly — the feature never switches accounts on top of an unclear record.

## The sidebar "Accounts" page

The new **Accounts** page in the sidebar maintains the entry table:

- Rotation only runs while **Enable account rotation** is checked; with no entries the page asks you to add one first.
- **Add** asks for the label, the first three digits, the last four digits and the UID, and only appends the entry after validation.
- **Edit** changes that account's profile and training goals; **Remove** takes it out of the list. The profile field only records a choice for now: no task on the main branch declares `Selected Profile` yet, so a successful switch changes no task's profile until the profile feature lands.
- **Move up** and **Move down** change the rotation order, and **Save** writes `configs/accounts.json`.
- A corrupt file is backed up as `accounts.corrupt-<time>.json` and the page reports that no account is in use, so an empty list never overwrites it.

## Limitations

- This feature is **experimental**: recognition matches text formats (the phone mask, the confirm button label, the bottom-left UID). Offline tests cover every branch, but real font weight, scaling and interface versions can still make a read fail — a failure only stops the rotation, it never clicks the wrong account.
- Only accounts already saved inside the game are supported; an account that needs a verification code cannot be switched by this feature.
- After a successful switch only keys that **already exist** in the task config are written. If the running version has no profile or training goal settings yet, that metadata stays on the entry and no new setting is created — which is also why the profile field is a placeholder.
- The `enabled` flag only accepts a boolean or an explicit `true`/`false` spelling; any other string is treated as off. A non-list `entries` value invalidates the whole file and the page reports it instead of raising.
