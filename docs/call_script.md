# Vaido welcome call script

The first call after the pharmacist enrols a patient. It is the same in Telugu, Kannada, Hindi and English
(all lines are fixed templates in `backend/i18n.py`; the patient hears their own language). No medical advice, ever.
Up to 180 seconds; every other reminder call stays under 45 seconds.

## 1. Opening and consent (nothing about medicines before the patient agrees)
> Namaskaram, this is an automated call from Sri Lakshmi Medicals, on behalf of pharmacist Asha.
> Your pharmacist has registered you for reminder calls. We will remind you to take your medicines, tell you before they finish, and help you reach your pharmacist. We do not give medical advice.
> To agree to these calls, press 1. To hear this again, press 2. If you do not want any calls, press 9.

| Key | What happens |
|---|---|
| **1** | Consent recorded from the patient's own key press (on top of the pharmacist's counter consent). Says: "Thank you. Your agreement is recorded. You can stop these calls any time by pressing 9." Then the main menu. |
| **2** | Repeats the explanation and the three choices. |
| **9** | "You will not get any more calls from Sri Lakshmi Medicals. Thank you." All calls stop. |
| any other | "Sorry, that number is not one of the choices." Then the three choices again. |

## 2. Main menu (after the patient pressed 1)
> Press 1 to hear your tablets and when to take them. Press 2 to know when we will call you. Press 3 for refills. Press 4 to talk to your pharmacist. Press 0 to hear these choices again. Press 9 to stop all calls.

| Key | What the patient hears | Then |
|---|---|---|
| **1** Tablets | Each confirmed medicine: name, how many, when, before or after food (the pharmacist's own rows). | menu |
| **2** Call times | "We call a short time after your dose time to check that you took your tablets, and 3 days before a medicine finishes, for your refill. Every call comes from Sri Lakshmi Medicals." | menu |
| **3** Refills | For each long-term medicine: "Your Metformin 500 will finish in about 28 days." Then: "When a medicine is about to finish, we will call you 3 days before. Then press 1, and Sri Lakshmi Medicals will keep it ready for you." | menu |
| **4** Pharmacist | "Your pharmacist will call you." An alert goes to the pharmacist's Alerts screen. "If you want, say a short message for your pharmacist now." (a short spoken message is attached to the alert) | ends |
| **0** Repeat | The choices again. | menu |
| **9** Stop | "You will not get any more calls from Sri Lakshmi Medicals. Thank you." All calls stop. | ends |
| 5, 6, 7, 8, *, # | "Sorry, that number is not one of the choices. On this call you can hear your tablets, when we will call you, or about refills, or talk to your pharmacist." | menu |

## 3. Every other call
Dose checks, refill calls and the rest keep their short menus. On any of them, a key that is not a choice gets
"Sorry, that number is not one of the choices." and the choices again; 0 repeats them; 9 always stops all calls.

## Where to see it
- Counter: each enrolled patient shows **Agreed on call** once they pressed 1, or **Waiting for call** until then.
- Alerts: a press of 4 appears as **Has a question**; **Show number** reveals the number to call back (logged).
