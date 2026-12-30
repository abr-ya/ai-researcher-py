# Math Tutor MVP Status — 2026-12-30

**Status:** Testable product pilot; release closure pending.

## Summary

Math Tutor can already be tested in the protected demo. A learner can choose a difficulty level, solve a generated linear equation step by step, receive checked feedback and hints, ask a limited question, and start another exercise. The core product flow and model-assisted question path have passed local and hosted acceptance checks. This is a working pilot, not yet a finished learner-facing product or a closed MVP release.

## What needs attention

1. **Learner experience and frontend.** The current React screen is a technical demo. It needs a clearer journey from choosing an exercise through solving it and deciding what to do next, along with a more welcoming exercise selection and learner home screen.
2. **Progress and learning record.** A solved exercise is confirmed in the current session, but Math Tutor does not keep a durable record of completed exercises or show learner statistics. Decide what progress to save, how to present it, and how it should guide the next exercise. This is a product and data decision as well as a UI task.
3. **DevOps and release.** Complete the remaining deployment, rollback, and post-release checks before calling Math Tutor MVP v0.1 released. Product acceptance has passed for MT01–19; the final release-related MT20 evidence and controlled release are still pending.
4. **User accounts and seamless access.** The demo uses temporary tester accounts, not a long-term learner identity system. Design this separately: either connect Math Tutor to accounts in the owner's Next.js blog or introduce dedicated accounts in the Researcher database. In either case, define a seamless sign-in and account-linking experience with the Next.js project before building learner history or a profile.

## Further product decisions

Decide how to measure learner progress and success, and whether families or teachers need any view of it. Also define the operating budget for model questions and whether user-facing plans or billing are needed; neither is part of the current learner flow. Identity, durable progress and billing are separate future decisions and do not block the learner UX work.

**Suggested sequence:** develop and test the improved frontend while v0.1 release checks continue; publish it after those checks close. Design long-term identity and progress separately.
