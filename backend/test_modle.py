from sentence_transformers import SentenceTransformer, util
import numpy as np

# Load the sentence transformer model
model = SentenceTransformer('all-MiniLM-L6-v2')
#model = SentenceTransformer('all-MiniLM-L6-v2')

# Query
query = "cloud computing infrastructure"

# Your original document chunks
document_array = {
    "26-1489": """Employment Policy - Attendance & Late Mark - 
    All the employees are expected to register their “in” and “out” time everyday through the time keeping system bio metrics.
    No body is allowed to go for any break after punch in.
    An employee reporting later than 10.00 am would be marked late.
    Anything above one late mark will be deductible to half day salary or half P/L.
    If an employee is marked late due to missed punch in should inform HR with his / her team leader approval within two days.
    No changes can be made after two days.
    Half Day and early leave are not applicable on Saturday, Also both can not be availed on the same day.
    Employees during probation would not be applicable for Early Leave.
    Employees are expected to be punctual at work. Any late arrival due to Travel inconvenience, Technical errors or any other reason must be personally reported to your Reporting Manager as soon as practicable (and prior to your normal starting time wherever possible).
    We expect you to give corrections of the attendance report immediately after the weekly / 1st monthly attendance mail only.
    To maintain discipline, any unapplied/unapproved leaves, weekly attendance discrepancies not corrected in time will be considered as WPL (Without paid leave).
    No Leaves/ corrections will be approved post Final attendance Mail.
    We strongly advise you to keep your attendance updated to avoid such condition.
    Attendance marked through CRM won’t be considered as present. First login should be though Bio matrix only.""",

    "26-1555": """Performance improvement - Policy - 
    If a written warning is to follow, the manager is to: 
    document it and give the employee a copy, give the employee the opportunity (and their support person the opportunity) to sign the warning, keep a copy on file.
    The warning must clearly define: the deficiency, a clear explanation of the expected standard, by when the employee needs to achieve it,
    how the business will help the employee achieve the improvement required, and consequences of failing to improve.
    The manager concerned will keep a record of all meetings, training and/or coaching given and a summary of discussions, and put a copy on the employee’s personnel file.
    This should include date, location and time of discussion. They will continue to support the employee and note the support they give, for example, training or counselling.
    If the employee’s performance or conduct doesn’t improve, the manager will give the employee a final written warning and follow steps 4–10 above.
    This document needs to warn the employee in clear terms Antraweb Technologies will terminate their employment if there is not enough improvement, and a sustained improvement in, their performance.""",

    "26-1483": """Welcome - 
    Congratulations on your appointment and welcome to the team of Antraweb Technologies!
    We are excited that you have decided to join us and look forward to a long, happy and successful relationship with you.
    Antraweb is expertise in IT consultancy and services. We provide Tally Solutions to the customers in various sectors.
    You have been hired because we believe you can help us to deliver high levels of customer satisfaction.
    Looking back at our eventful and successful journey we hereby present you a company with strong and sustainable presence in the market which will enable you to develop and grow as an efficient and dedicated professional by virtue of your progressive performance as an integral part of the company.
    As a performance driven organization, our organizational culture is focused upon constant development and growth and we hope that you will continue with this legacy.
    The purpose of this Manual is to introduce you the Entrant Technologies Pvt. Ltd. And to give some information about our history, our clients and what we do.
    You will also find information about the terms and conditions of employment, our expectations around your behavior and our policies and procedures.
    This Manual is by no means an exhaustive guide to your employment with us. It has been developed to act as a resource and reference for you.
    This Manual will be updated as required as our business evolves and grows. You will be notified of any changes as they occur.
    If you have any questions about the content please do not hesitate to contact Human Resource Team.""",

    "26-1547": """Holiday & Leave Policy - Advising of pregnancy - 
    Antraweb Technologies encourages employees to inform their manager of their pregnancy as soon as possible.
    However, we respect that an employee may not wish to advise us of her pregnancy earlier than the minimum notice period.
    We also respect an employee’s wishes regarding when it is appropriate to tell colleagues about the pregnancy."""
}

# Encode the query and documents
query_emb = model.encode(query, convert_to_tensor=True)
doc_embs = model.encode(list(document_array.values()), convert_to_tensor=True)

# Calculate cosine similarities
cos_scores = util.cos_sim(query_emb, doc_embs)[0].cpu().numpy()

# Normalize scores from [-1, 1] to [0, 1]
normalized_scores = (cos_scores + 1) / 2

# Print the scores
print("\n?? Semantic Relevance Scores (0–1):\n")
for (doc_id, _), score in zip(document_array.items(), normalized_scores):
    status = "? Relevant" if score > 0.5 else "? Not Relevant"
    print(f"{doc_id}: Score = {score:.4f} ? {status}")
