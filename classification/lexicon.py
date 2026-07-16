"""
classification/lexicon.py
Weighted term lexicon mapping evidence to ISIC Rev. 5 divisions.
Student: 23135689

Each entry maps an ISIC Rev. 5 division code to (term, weight) pairs.

WEIGHTS
  3 = strongly diagnostic. The term alone is good evidence for the division
      ("immunization" -> 86 Human health activities).
  2 = indicative. Points at the division but also occurs elsewhere.
  1 = weak. Only meaningful when it stacks with other terms.

Terms are matched case-insensitively on word boundaries, so multi-word phrases
("labour force", "primary school") are matched as phrases.

DESIGN NOTE - what is deliberately NOT in here
----------------------------------------------
The corpus is survey microdata documentation. Words like "survey",
"questionnaire", "household", "respondent", "sample", "interview" and "data"
occur in essentially every document in both repositories and therefore carry
zero discriminating power. Including them would hand every project the same
class. They live in STOPTERMS below instead and are stripped before scoring.

The lexicon covers all 87 divisions so that no division is unreachable by
construction, but coverage is deepest for the divisions that survey research
actually concerns (agriculture, education, health, public administration,
finance, employment).
"""

# ---------------------------------------------------------------------------
# Terms so common in this corpus that they discriminate nothing.
# ---------------------------------------------------------------------------
STOPTERMS = {
    "survey", "questionnaire", "household", "respondent", "respondents",
    "interview", "interviews", "interviewer", "sample", "sampling", "data",
    "dataset", "microdata", "study", "research", "project", "report",
    "analysis", "statistics", "statistical", "variable", "variables",
    "question", "questions", "answer", "module", "section", "population",
    "national", "country", "region", "year", "total", "number", "percent",

    # Funder / producer / sponsor names. These are attribution, not topic.
    #
    # Measured: leaving these scorable made "99 Activities of extraterritorial
    # organizations and bodies" the 3rd most common IHSN class with 42 projects.
    # Every one was a false positive - a UNHCR post-distribution monitoring
    # survey of shelter materials scored 99 because UNHCR paid for it, and a
    # UNICEF-funded child labour survey scored 99 because UNICEF is named on
    # every page. ISIC division 99 means the economic activity OF an
    # extraterritorial body (staffing an embassy), not "a project this body
    # funded". These names appear in the producer/sponsor metadata of nearly
    # every IHSN project, so they discriminate nothing and mislead a lot.
    "world bank", "unicef", "unhcr", "wfp", "undp", "unfpa", "unesco",
    "united nations", "oecd", "imf", "usaid", "dfid", "ilo", "who",
    "european union", "eurostat", "international organization",
}

LEXICON = {
    # ===================== A  Agriculture, forestry and fishing ============
    "01": [("crop", 3), ("crops", 3), ("livestock", 3), ("farming", 3),
           ("farmer", 3), ("farmers", 3), ("agriculture", 2), ("agricultural", 2),
           ("harvest", 3), ("maize", 3), ("cereal", 3), ("rice", 2),
           ("wheat", 3), ("sorghum", 3), ("millet", 3), ("cassava", 3),
           ("irrigation", 3), ("fertilizer", 3), ("fertiliser", 3),
           ("cattle", 3), ("poultry", 3), ("goat", 2), ("sheep", 2),
           ("plantation", 3), ("agronomy", 3), ("seed", 2), ("pesticide", 3),
           ("smallholder", 3), ("arable", 3), ("horticulture", 3),
           ("cultivation", 3), ("agrarian", 3), ("dairy farming", 3)],
    "02": [("forestry", 3), ("logging", 3), ("timber", 3), ("deforestation", 3),
           ("forest", 2), ("silviculture", 3), ("woodland", 2), ("sawlog", 3),
           ("reforestation", 3)],
    "03": [("fishery", 3), ("fisheries", 3), ("fishing", 3), ("aquaculture", 3),
           ("fisherman", 3), ("fish farming", 3), ("trawler", 3),
           ("fish stock", 3), ("marine harvest", 3)],

    # ===================== B  Mining and quarrying =========================
    "05": [("coal", 3), ("lignite", 3), ("coal mining", 3), ("colliery", 3)],
    "06": [("crude petroleum", 3), ("natural gas extraction", 3),
           ("oil field", 3), ("offshore drilling", 3), ("petroleum extraction", 3),
           ("oil and gas", 2), ("upstream oil", 3)],
    "07": [("metal ore", 3), ("iron ore", 3), ("gold mining", 3),
           ("copper mining", 3), ("bauxite", 3), ("uranium ore", 3)],
    "08": [("quarrying", 3), ("quarry", 3), ("gravel", 2), ("limestone", 2),
           ("salt extraction", 3), ("gemstone", 3), ("artisanal mining", 3)],
    "09": [("mining support", 3), ("drilling service", 3), ("well service", 3)],

    # ===================== C  Manufacturing ================================
    "10": [("food processing", 3), ("food manufacturing", 3), ("bakery", 3),
           ("milling", 2), ("dairy processing", 3), ("meat processing", 3),
           ("canning", 3), ("food industry", 2)],
    "11": [("beverage", 3), ("brewery", 3), ("brewing", 3), ("distillery", 3),
           ("soft drink", 3), ("bottling", 3), ("winery", 3)],
    "12": [("tobacco", 3), ("cigarette manufacturing", 3), ("tobacco industry", 3)],
    "13": [("textile", 3), ("textiles", 3), ("spinning mill", 3), ("weaving", 3),
           ("yarn", 3), ("fabric", 2), ("cotton mill", 3)],
    "14": [("apparel", 3), ("garment", 3), ("clothing manufacture", 3),
           ("wearing apparel", 3), ("tailoring", 2)],
    "15": [("leather", 3), ("footwear", 3), ("tannery", 3), ("shoe manufacture", 3)],
    "16": [("sawmill", 3), ("wood product", 3), ("plywood", 3), ("cork", 2),
           ("carpentry manufacture", 2)],
    "17": [("paper mill", 3), ("pulp and paper", 3), ("paperboard", 3),
           ("paper product", 2)],
    "18": [("printing industry", 3), ("printing press", 2), ("reproduction of recorded media", 3)],
    "19": [("coke oven", 3), ("petroleum refining", 3), ("refinery", 3)],
    "20": [("chemical industry", 3), ("chemicals manufacture", 3),
           ("petrochemical", 3), ("fertilizer production", 3), ("paint manufacture", 3),
           ("industrial chemical", 3)],
    "21": [("pharmaceutical", 3), ("pharmaceuticals", 3), ("drug manufacture", 3),
           ("vaccine production", 3), ("medicinal product", 2)],
    "22": [("rubber", 3), ("plastic product", 3), ("plastics manufacture", 3),
           ("tyre", 3), ("tire manufacture", 3)],
    "23": [("cement", 3), ("glass manufacture", 3), ("ceramic", 3),
           ("concrete product", 3), ("brick", 2)],
    "24": [("steel", 3), ("smelting", 3), ("foundry", 3), ("basic metal", 3),
           ("aluminium production", 3), ("iron and steel", 3)],
    "25": [("fabricated metal", 3), ("metalworking", 3), ("welding", 2),
           ("cutlery", 3), ("metal structure", 2)],
    "26": [("electronic component", 3), ("semiconductor", 3),
           ("computer manufacture", 3), ("optical instrument", 3),
           ("electronics manufacturing", 3)],
    "27": [("electrical equipment", 3), ("electric motor", 3), ("battery manufacture", 3),
           ("wiring device", 3), ("transformer manufacture", 3)],
    "28": [("machinery manufacture", 3), ("machine tool", 3), ("industrial machinery", 3),
           ("agricultural machinery", 3)],
    "29": [("motor vehicle", 3), ("automotive", 3), ("car manufacture", 3),
           ("trailer", 2), ("vehicle assembly", 3)],
    "30": [("shipbuilding", 3), ("aerospace", 3), ("aircraft manufacture", 3),
           ("railway rolling stock", 3), ("motorcycle manufacture", 3)],
    "31": [("furniture", 3), ("furniture manufacture", 3)],
    "32": [("jewellery", 3), ("jewelry", 3), ("toy manufacture", 3),
           ("musical instrument", 3), ("sporting goods manufacture", 3),
           ("medical device manufacture", 3)],
    "33": [("machinery repair", 3), ("equipment installation", 3),
           ("industrial repair", 3)],

    # ===================== D / E  Utilities ================================
    "35": [("electricity supply", 3), ("power generation", 3), ("electric utility", 3),
           ("electrification", 3), ("power grid", 3), ("gas supply", 3),
           ("steam supply", 3), ("air conditioning supply", 3), ("hydropower", 3),
           ("electricity", 2), ("energy supply", 2)],
    "36": [("water supply", 3), ("drinking water", 3), ("water collection", 3),
           ("water treatment", 3), ("borehole", 3), ("piped water", 3),
           ("water point", 3), ("potable water", 3), ("water sector", 3),
           ("water utility", 3), ("water service", 3), ("water source", 3),
           ("tap water", 3), ("well water", 2), ("water access", 3),
           ("water", 1)],
    "37": [("sewerage", 3), ("sewage", 3), ("wastewater", 3), ("latrine", 3),
           ("sanitation", 3), ("septic", 3), ("toilet facility", 2)],
    "38": [("waste collection", 3), ("waste management", 3), ("landfill", 3),
           ("recycling", 3), ("refuse disposal", 3), ("solid waste", 3)],
    "39": [("remediation", 3), ("site cleanup", 3), ("decontamination", 3)],

    # ===================== F  Construction =================================
    "41": [("residential building", 3), ("building construction", 3),
           ("housing construction", 3), ("dwelling construction", 3)],
    "42": [("civil engineering", 3), ("road construction", 3), ("bridge construction", 3),
           ("infrastructure construction", 3), ("highway construction", 3)],
    "43": [("plumbing", 3), ("electrical installation", 3), ("demolition", 3),
           ("specialized construction", 3), ("masonry", 3), ("roofing", 3)],

    # ===================== G  Trade ========================================
    "46": [("wholesale", 3), ("wholesaler", 3), ("distribution trade", 2),
           ("wholesale trade", 3), ("cross border trade", 3),
           ("cross-border trade", 3), ("import", 2), ("export", 2),
           ("trader", 3), ("trading", 2), ("commodity trade", 3),
           ("merchant", 3), ("customs", 2)],
    "47": [("retail", 3), ("retailer", 3), ("retail trade", 3), ("shop", 2),
           ("supermarket", 3), ("market vendor", 3), ("kiosk", 2),
           ("street vending", 3), ("grocery", 2), ("informal trade", 2),
           ("market stall", 3)],

    # ===================== H  Transportation and storage ===================
    "49": [("road transport", 3), ("land transport", 3), ("trucking", 3),
           ("railway transport", 3), ("bus service", 3), ("taxi", 3),
           ("pipeline transport", 3), ("freight road", 3)],
    "50": [("water transport", 3), ("shipping", 3), ("maritime transport", 3),
           ("ferry", 3), ("port traffic", 2), ("inland waterway", 3)],
    "51": [("air transport", 3), ("airline", 3), ("aviation", 3), ("airport", 2)],
    "52": [("warehousing", 3), ("storage facility", 3), ("logistics", 3),
           ("cargo handling", 3), ("supply chain", 2)],
    "53": [("postal", 3), ("courier", 3), ("mail delivery", 3)],

    # ===================== I  Accommodation and food service ===============
    "55": [("hotel", 3), ("accommodation service", 3), ("guest house", 3),
           ("tourist accommodation", 3), ("hostel", 3), ("campsite", 3)],
    "56": [("restaurant", 3), ("catering", 3), ("food service", 3),
           ("cafe", 2), ("canteen", 3), ("food vendor", 3)],

    # ===================== J  Publishing / broadcasting / content ==========
    "58": [("publishing", 3), ("book publishing", 3), ("newspaper publishing", 3),
           ("magazine", 2), ("journal publishing", 3), ("software publishing", 3)],
    "59": [("motion picture", 3), ("film production", 3), ("television programme", 3),
           ("sound recording", 3), ("music publishing", 3), ("cinema", 3),
           ("video production", 3)],
    "60": [("broadcasting", 3), ("radio broadcast", 3), ("television broadcast", 3),
           ("news agency", 3), ("radio listening", 3), ("tv viewing", 3),
           ("broadcaster", 3), ("content distribution", 2)],

    # ===================== K  Telecom / IT =================================
    "61": [("telecommunication", 3), ("telecommunications", 3), ("mobile phone", 3),
           ("mobile network", 3), ("telephony", 3), ("broadband", 3),
           ("cellular", 3), ("telecom operator", 3), ("sim card", 3)],
    "62": [("computer programming", 3), ("software development", 3),
           ("it consultancy", 3), ("programming language", 2),
           ("software engineering", 3)],
    "63": [("data processing", 3), ("hosting", 3), ("web portal", 3),
           ("computing infrastructure", 3), ("cloud computing", 3),
           ("internet use", 2), ("online service", 2), ("search engine", 3)],

    # ===================== L  Finance and insurance ========================
    "64": [("banking", 3), ("bank", 2), ("credit", 2), ("microfinance", 3),
           ("loan", 2), ("savings account", 3), ("financial service", 3),
           ("microcredit", 3), ("mobile money", 3), ("remittance", 3),
           ("lending", 3), ("financial inclusion", 3)],
    "65": [("insurance", 3), ("reinsurance", 3), ("pension fund", 3),
           ("life insurance", 3), ("health insurance", 3), ("annuity", 3)],
    "66": [("financial auxiliary", 3), ("insurance broker", 3),
           ("fund management", 3), ("securities broker", 3)],

    # ===================== M  Real estate ==================================
    "68": [("real estate", 3), ("property market", 3), ("housing market", 3),
           ("rent", 2), ("tenancy", 3), ("landlord", 3), ("dwelling", 2),
           ("housing tenure", 3), ("property value", 3)],

    # ===================== N  Professional, scientific, technical ==========
    "69": [("legal service", 3), ("accounting", 3), ("law firm", 3),
           ("auditing", 3), ("notary", 3), ("bookkeeping", 3)],
    "70": [("head office", 3), ("management consultancy", 3),
           ("business consulting", 3), ("corporate governance", 2)],
    "71": [("architectural", 3), ("engineering service", 3), ("technical testing", 3),
           ("surveying", 2), ("architecture firm", 3)],
    "72": [("scientific research", 3), ("research and development", 3),
           ("experimental development", 3), ("r&d", 3), ("laboratory research", 3),
           ("social science research", 3), ("academic research", 2),
           ("scientific development", 2)],
    "73": [("advertising", 3), ("market research", 3), ("public relations", 3),
           ("opinion polling", 3), ("marketing", 2), ("brand", 2)],
    "74": [("translation service", 3), ("photography service", 3),
           ("design service", 2), ("specialised design", 3)],
    "75": [("veterinary", 3), ("animal health", 3), ("veterinarian", 3)],

    # ===================== O  Administrative and support ===================
    "77": [("rental service", 3), ("leasing", 3), ("equipment rental", 3),
           ("car rental", 3)],
    "78": [("employment agency", 3), ("recruitment", 3), ("labour market", 3),
           ("labor market", 3), ("employment service", 3), ("job placement", 3),
           ("temporary staffing", 3), ("unemployment", 2), ("labour force", 3),
           ("labor force", 3), ("job search", 3), ("employment", 2),
           ("working conditions", 2), ("wage", 2), ("occupational", 2)],
    "79": [("travel agency", 3), ("tour operator", 3), ("tourism", 3),
           ("tourist", 2)],
    "80": [("security service", 3), ("private security", 3), ("investigation service", 3),
           ("surveillance service", 3)],
    "81": [("cleaning service", 3), ("landscape service", 3), ("building maintenance", 3),
           ("facility management", 3)],
    "82": [("call centre", 3), ("call center", 3), ("office administrative", 3),
           ("business support service", 3), ("outsourcing", 2)],

    # ===================== P  Public administration ========================
    "84": [("public administration", 3), ("government", 2), ("ministry", 2),
           ("public sector", 3), ("public expenditure", 3), ("municipality", 3),
           ("local government", 3), ("civil service", 3), ("taxation", 3),
           ("public policy", 3), ("defence", 3), ("defense", 3), ("military", 3),
           ("police", 3), ("social security", 3), ("election", 3),
           ("voting", 3), ("voter", 3), ("parliament", 3), ("governance", 2),
           ("corruption", 3), ("public service delivery", 3),
           ("public finance", 3), ("state budget", 3), ("political party", 3),
           ("referendum", 3), ("democracy", 2), ("citizenship", 2)],

    # ===================== Q  Education ====================================
    "85": [("education", 3), ("school", 3), ("pupil", 3), ("pupils", 3),
           ("teacher", 3), ("teachers", 3), ("classroom", 3), ("curriculum", 3),
           ("student", 2), ("students", 2), ("university", 3), ("schooling", 3),
           ("primary school", 3), ("secondary school", 3), ("enrolment", 3),
           ("enrollment", 3), ("literacy", 3), ("higher education", 3),
           ("vocational training", 3), ("kindergarten", 3), ("tuition", 3),
           ("academic achievement", 3), ("dropout", 3), ("educational attainment", 3),
           ("learning outcome", 3), ("teaching", 2)],

    # ===================== R  Health and social work =======================
    "86": [("health", 2), ("hospital", 3), ("clinic", 3), ("patient", 3),
           ("physician", 3), ("doctor", 2), ("nurse", 3), ("medical", 2),
           ("disease", 3), ("morbidity", 3), ("mortality", 3), ("malaria", 3),
           ("hiv", 3), ("aids", 2), ("tuberculosis", 3), ("immunization", 3),
           ("immunisation", 3), ("vaccination", 3), ("maternal health", 3),
           ("child health", 3), ("nutrition", 3), ("malnutrition", 3),
           ("stunting", 3), ("anaemia", 3), ("anemia", 3), ("health facility", 3),
           ("antenatal", 3), ("contraceptive", 3), ("family planning", 3),
           ("fertility", 2), ("epidemiology", 3), ("mental health", 3),
           ("healthcare", 3), ("health care", 3), ("diagnosis", 3),
           ("treatment", 2), ("breastfeeding", 3), ("covid", 3), ("pandemic", 2)],
    "87": [("nursing home", 3), ("residential care", 3), ("care home", 3),
           ("elderly care facility", 3)],
    "88": [("social work", 3), ("social assistance", 3), ("welfare service", 3),
           ("child protection", 3), ("cash transfer", 3), ("social protection", 3),
           ("safety net", 3), ("humanitarian assistance", 3), ("refugee", 3),
           ("food aid", 3), ("poverty alleviation", 2), ("disability support", 3),
           ("counselling service", 2), ("day care", 3)],

    # ===================== S  Arts, sports and recreation ==================
    "90": [("performing arts", 3), ("theatre", 3), ("artist", 3),
           ("arts creation", 3), ("concert", 3), ("dance performance", 3)],
    "91": [("library", 3), ("archive", 2), ("museum", 3), ("cultural heritage", 3),
           ("heritage site", 3), ("botanical garden", 3)],
    "92": [("gambling", 3), ("betting", 3), ("lottery", 3), ("casino", 3)],
    "93": [("sport", 3), ("sports", 3), ("recreation", 3), ("fitness", 3),
           ("amusement park", 3), ("athletic", 3), ("football club", 3),
           ("leisure activity", 2)],

    # ===================== T  Other service activities =====================
    "94": [("trade union", 3), ("membership organization", 3), ("religious organization", 3),
           ("church", 3), ("mosque", 3), ("professional association", 3),
           ("civil society organization", 3), ("ngo", 2), ("association member", 3)],
    "95": [("computer repair", 3), ("household goods repair", 3),
           ("vehicle repair", 3), ("phone repair", 3)],
    "96": [("hairdressing", 3), ("beauty salon", 3), ("funeral", 3),
           ("laundry service", 3), ("personal service", 2)],

    # ===================== U  Households as employers ======================
    "97": [("domestic worker", 3), ("domestic personnel", 3), ("household employer", 3),
           ("housemaid", 3), ("domestic servant", 3)],
    "98": [("subsistence production", 3), ("own use production", 3),
           ("subsistence farming", 2), ("undifferentiated household", 3)],

    # ===================== V  Extraterritorial organizations ===============
    # Only terms describing the ACTIVITY of an extraterritorial body belong
    # here. The organisation names that used to sit in this division are now
    # STOPTERMS - see the note there for why they produced 42 false positives.
    "99": [("extraterritorial", 3), ("embassy", 3), ("consulate", 3),
           ("diplomatic mission", 3), ("diplomatic corps", 3)],
}


def all_terms():
    """Flatten to a list of (term, division, weight), longest phrase first."""
    out = []
    for code, terms in LEXICON.items():
        for term, weight in terms:
            if term in STOPTERMS:
                continue
            out.append((term, code, weight))
    out.sort(key=lambda t: -len(t[0]))
    return out


def coverage():
    """Divisions covered by the lexicon - used by the self-check in tests."""
    return set(LEXICON.keys())
