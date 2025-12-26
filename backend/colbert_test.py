import sys
sys.path.append(r"D:\Profiles\azar\ColBERT")  # <-- Path to local ColBERT repo

from colbert.infra import ColBERTConfig, Run
from colbert import ColBERT
from colbert.data import Collection, Queries
from colbert.indexing.loaders import ColBERTIndexer
from colbert.searcher import Searcher
import os

chunks = [
    "Employees are entitled to 12 days of paid leave per year.",
    "The leave policy covers sick leave, casual leave, and earned leave.",
    "To apply for leave, use the company HRMS portal.",
    "Uninformed absence is subject to disciplinary action.",
    "You can carry forward unused leave to the next calendar year."
]

query = "How many paid leaves do I get annually?"

# Save collection (chunks)
with open("collection.tsv", "w") as f:
    for i, chunk in enumerate(chunks):
        f.write(f"{i}\t{chunk}\n")

# Save queries
with open("queries.tsv", "w") as f:
    f.write(f"0\t{query}\n")

config = ColBERTConfig(nbits=2)  # you can tune this

with Run().context():
    ColBERTIndexer(index_root="./", index_name="sample_index", config=config).run(
        collection="collection.tsv",
        overwrite=True
    )

with Run().context():
    searcher = Searcher(index="./sample_index", config=config)

    results = searcher.search_all(Queries(path="queries.tsv"), k=5)
    print("Ranking Results:")
    for doc_id, score in results[0]:
        print(f"Score: {score:.2f} | Text: {chunks[int(doc_id)]}")