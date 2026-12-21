# HSS V0.7.0-alpha69-p1 · synthetic QA only

Not cleared for production or push to a watched branch. No shared live business storage. Do not enter real customer information.

If a later authorised test deployment is needed, assemble all three batches in one private local tree, verify SHA256SUMS.txt, then verify the actual target branch and preview/PR rules. Never upload the three batches directly to a watched branch. Retain catalog/, index.html, hss-chat.js, server.py and Dockerfile in their original locations.

The app can run locally using the Dockerfile (not independently built) or Python 3.12. To verify the exact test build, /api/version must report V0.7.0-alpha69-p1 and the index hash must match SHA256SUMS.txt. Never commit passwords or test/live databases.

Alpha76 billing sync draft: 15 targeted unittest tests passed; browser acceptance blocked.
