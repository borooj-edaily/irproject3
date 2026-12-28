# B9 â€” Ranking errors in the Reuters experiment

The saved evaluation compares the top 20 results per system across 15 queries. System D combines BM25, semantic similarity, publication time and location. Its mean P@10 was 0.7400, MAP was 0.6413 and nDCG@10 was 0.7196. D improved nDCG@10 over A on 13 queries and tied on Q2 and Q12.

## Q2 â€” OPEC oil prices in the Persian Gulf, 25â€“31 March 1987

Articles 6208 and 6177 share a headline and occupy the first two positions in D. Both came from Brussels on 17 March. Their keyword matches outweighed the missing date and location bonuses. Repeated headlines also reduced variety. The two Kuwait stories graded 2 appeared at ranks 15 and 16. Both were dated 24 March, one day outside the requested range. All ten leading results received partial credit, giving D an nDCG@10 of 0.5821.

## Q8 â€” Bank mergers in New York

The top two stories concern TEMCO Service Industries (6188) and Whippany Paper Board (5303). Both match the city and the word merger. Neither concerns a bank merger. Only two of the first ten results were relevant. The first grade 2 match ranked seventh. A phrase or entity check could help distinguish bank mergers from other transactions.

## Q11 â€” Sugar production in Brazil, June 1987

Article 3639 ranked first in both A and D. It discusses Thai sugar production and carries a London dateline of 11 March. The headline closely matches the topic. Time and location contribute soft bonuses, so a distant report can still rank first. D improved nDCG@10 from 0.4690 to 0.7753 while retaining this error at rank one.

The scores use the supplied Brooj judgments and AI-assisted Badri judgments. Some judgments allow nearby dates. The results describe the pooled articles and the recorded grades.
