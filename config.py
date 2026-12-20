PROFILE = {
    "name": "Rahul Koyilada",
    "batch_years": [2026, 2027],       # batches you are eligible for
    "max_years_experience": 2,         # reject jobs requiring more than this
    "min_score": 30,                   # only notify for jobs scoring at least this

    "preferred_locations": [
        "visakhapatnam", "vizag", "hyderabad", "bengaluru", "bangalore",
        "chennai", "pune", "remote",
    ],

    # Searches sent to job APIs
    "search_queries": [
        "graduate engineer trainee mechanical",
        "mechanical design engineer fresher",
        "hydraulics pneumatics engineer fresher",
        "fluid power engineer trainee",
        "CFD engineer fresher",
        "CAE simulation engineer intern",
        "ANSYS engineer fresher",
        "mechanical R&D intern",
        "product development engineer trainee",
        "manufacturing engineer trainee",
        "mechanical engineering intern 2027",
    ],

    # Keyword -> weight. Matched against title + description.
    "keywords": {
        "hydraulic": 10, "pneumatic": 10, "fluid power": 10,
        "cfd": 8, "cae": 8, "ansys": 8, "altair": 6, "fea": 6,
        "simulation": 5, "fluid mechanics": 6, "fluid": 4,
        "autocad": 6, "solidworks": 6, "catia": 6, "onshape": 4,
        "matlab": 4, "machine design": 5, "mechanical": 5,
        "design": 4, "product development": 5, "manufacturing": 4,
        "thermodynamics": 3, "gd&t": 3, "maintenance": 2, "quality": 2,
    },

    # Adds points when these words appear in the job title
    "title_boost": [
        "mechanical", "hydraulic", "pneumatic", "cfd", "cae", "fluid",
        "simulation", "design engineer", "trainee", "intern", "graduate engineer",
    ],

    # Optional company career boards (free public APIs).
    # Greenhouse: open boards.greenhouse.io/<slug> in a browser to check the slug.
    "greenhouse_boards": [
        # "example-company",
    ],
    # Lever: open jobs.lever.co/<slug> in a browser to check the slug.
    "lever_companies": [
        # "example-company",
    ],
}
