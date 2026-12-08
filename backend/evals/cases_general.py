"""More labelled eval cases (see evals/cases.py for the format and labelling rules). Synthetic people only.

Non-software roles: finance, banking, sales, marketing, HR, support, operations, healthcare, education, legal,
engineering, quality, hospitality, retail, admin, writing and design, in Indian, Singapore and global contexts.
A check with ok=("not extracted",) marks JD noise (benefits, EEO text, a company blurb) that must not become a
requirement.
"""

from evals.cases import Case, Check

# --- Finance and accounting ----------------------------------------------------------------------------------------

AUDIT_MANAGER_JD = """Audit Manager - Statutory Audit
About us
Mehta Rao & Associates is a 40-partner Chartered Accountancy firm with offices in Mumbai, Pune and Bengaluru.
Requirements
- Qualified Chartered Accountant, member of ICAI
- 5+ years of statutory audit experience, including articleship
- Strong knowledge of Ind AS and Standards on Auditing
- Lead audit engagements for listed and unlisted companies and review working papers
- GST and income tax compliance review
- Must be based in Mumbai; travel to client sites up to 40%
Nice to have
- SAP FICO exposure
- Experience with IFC (internal financial controls) testing
What we offer
- Group health insurance and annual CPE sponsorship"""

CA_RESUME = """Rohan Deshmukh
CA (ICAI member since 2021) | Mumbai

EXPERIENCE
Audit Assistant Manager, Kale Shah & Co. (Aug 2021 - Present)
- Led statutory audits of 9 unlisted manufacturing and NBFC clients with turnover up to Rs 1,800 crore
- Reviewed working papers of a 6-member team and signed off audit files under SA 230
- Applied Ind AS 115 and Ind AS 116 on revenue and lease adjustments for 4 clients
- Reviewed GST reconciliations (GSTR-2B vs books) and tax audit reports in Form 3CD

Articled Assistant, Kale Shah & Co. (Jul 2018 - Jul 2021)
- Vouching, bank audit and stock audit fieldwork for 20+ clients
- Prepared draft financial statements and tax computations

EDUCATION
CA Final (ICAI), Nov 2020; B.Com, Mumbai University, 2018

SKILLS
Statutory audit, Ind AS, GST, Tally, CaseWare, Excel"""

CA_INTER_RESUME = """Sneha Kulkarni
Audit Associate | Pune

EXPERIENCE
Audit Associate, Joshi Patil & Co. (Jan 2024 - Present)
- Fieldwork on statutory audits of 6 private limited companies
- Prepared lead schedules and tested revenue and payroll cycles
- Assisted seniors with GST annual return (GSTR-9) reconciliations

Articled Assistant, Joshi Patil & Co. (Dec 2020 - Dec 2023)
- Bank branch audits, stock audits and tax audit support

EDUCATION
CA Intermediate (both groups cleared, 2020); CA Final - appearing May 2027
B.Com, Savitribai Phule Pune University, 2019

SKILLS
Audit fieldwork, GST, Tally Prime, Excel"""

ACCOUNTS_EXEC_JD = """Accounts Executive
Chennai | Full-time

Responsibilities
- Day-to-day bookkeeping, voucher entry and bank reconciliation in Tally ERP 9 / TallyPrime
- Prepare and file monthly GST returns (GSTR-1, GSTR-3B)
- TDS computation, deduction and quarterly returns
- Accounts payable and vendor ledger reconciliation
Requirements
- B.Com or M.Com
- 2-4 years of accounting experience
- Working knowledge of Tamil and English"""

ZOHO_ACCOUNTANT_RESUME = """Karthika Murugan
Accountant | Coimbatore

EXPERIENCE
Accountant, Velan Textiles Pvt Ltd (Jun 2022 - Present)
- Maintained books of accounts in Zoho Books for 2 entities: purchase, sales and journal vouchers
- Filed GSTR-1 and GSTR-3B every month and reconciled input tax credit with GSTR-2B
- Computed TDS on contractor and rent payments and filed quarterly 26Q returns
- Reconciled 3 bank accounts and 150+ vendor ledgers each month

Accounts Assistant, Sri Ganesh Traders (May 2021 - May 2022)
- Billing, cash book and petty cash

EDUCATION
B.Com (Computer Applications), PSG College, 2021

LANGUAGES
Tamil, English"""

ACCOUNTS_DUMP = """Ramya K
Tally ERP 9, TallyPrime, GST returns, GSTR-1, GSTR-3B, TDS, bank reconciliation, vendor ledger, accounts payable,
B.Com, Tamil, English"""

INTERNAL_AUDIT_JD = """Internal Auditor
Requirements
- 3+ years in internal audit or risk-based audit, ideally in a Big 4 firm or a large corporate
- Plan and execute risk-based internal audits of procure-to-pay, order-to-cash and inventory cycles
- Evaluate internal controls and document findings under SOX or IFC frameworks
- Present audit observations to the audit committee
- CIA or CA qualification
Preferred
- Data analytics for audit with ACL or IDEA"""

SG_TAX_JD = """Tax Senior, Corporate Tax (Singapore)
Our client, a mid-sized accounting firm in Singapore, is hiring.
Requirements
- CPA (ISCA) or ACCA qualified
- 3+ years of Singapore corporate tax compliance
- Prepare Form C and Form C-S filings with IRAS
- GST registration, quarterly GST F5 returns and GST audits
- Tax computations, capital allowances and group relief claims
- Proficiency in Excel; experience with Xero is a plus
Benefits
- 14 days annual leave, AWS bonus, flexible hybrid working"""

ACCA_TAX_RESUME = """Lim Wei Ling
Tax Associate | Singapore

EXPERIENCE
Tax Associate, Harbourline Advisory Pte Ltd (Feb 2023 - Present)
- Prepared Form C-S and Form C returns for 60+ SME clients and handled IRAS queries
- Computed capital allowances, donations and group relief transfers
- Filed quarterly GST F5 returns for 25 clients and supported 3 clients through IRAS GST compliance reviews

Audit Associate, Tan & Partners PAC (Aug 2021 - Jan 2023)
- Statutory audit fieldwork for SMEs under SFRS

EDUCATION
ACCA (Member, 2024)
Bachelor of Accountancy, Nanyang Business School, 2021

SKILLS
Excel, Xero, QuickBooks, CorpTax"""

SAP_FICO_JD = """SAP FICO Consultant
Requirements
- 4+ years as an SAP FICO consultant with at least 2 full-cycle implementations
- Configure GL, AP, AR, asset accounting and controlling (cost centres, profit centres)
- S/4HANA Finance migration experience
- Write functional specifications and support UAT
- Client-facing communication
Nice to have
- SAP certification in S/4HANA Financial Accounting
- Experience with Indian GST localisation"""

SAP_FICO_RESUME = """Arvind Subramanian
SAP FI/CO Functional Consultant

EXPERIENCE
Senior Consultant, Brightpath Consulting (Apr 2021 - Current)
- Configured FI (GL, AP, AR, asset accounting) and CO (cost centre and profit centre accounting) for 3 implementations
- Led the finance stream of an ECC to S/4HANA migration for a cement manufacturer
- Wrote functional specs for 40+ RICEFW objects and ran UAT with business users

Associate Consultant, Infosoft Systems (Jul 2019 - Mar 2021)
- Production support for SAP FI tickets and month-end closing
- GST configuration and e-invoicing integration for Indian entities

CERTIFICATIONS
SAP Certified Application Associate - Financial Accounting with SAP ERP 6.0"""

# --- Banking ---------------------------------------------------------------------------------------------------------

PRIORITY_RM_JD = """Relationship Manager - Priority Banking
Requirements
- 8+ years in banking, of which at least 3 in relationship management
- Manage a book of HNI clients; cross-sell mutual funds, insurance and deposits
- NISM Series V-A (Mutual Fund Distributors) certification
- Sound knowledge of KYC and AML norms
- Must be based in Mumbai
About Arcadia Bank
Arcadia Bank is one of India's fastest-growing private banks, with 600 branches. We value diversity and are an \
equal opportunity employer."""

BANKER_RESUME = """Farhan Qureshi
Relationship Manager | Mumbai

EXPERIENCE
Relationship Manager - Wealth, Coastline Bank (Jun 2022 - Present)
- Manage 140 HNI families with AUM of Rs 310 crore
- Cross-sold mutual funds, life insurance and fixed deposits; 118% of FY26 target
- Completed periodic KYC refresh and AML alert reviews for the portfolio

Personal Banker, Coastline Bank (Jan 2021 - May 2022)
- CASA acquisition and account servicing at the Andheri branch

Sales Officer, Securelife Insurance (Jul 2014 - Dec 2020)
- Sold term and ULIP policies through bancassurance partners

CERTIFICATIONS
NISM Series V-A: Mutual Fund Distributors; IRDAI licence"""

CREDIT_ANALYST_JD = """Credit Analyst - Corporate Banking
Requirements
- 2+ years of credit appraisal experience in a bank or NBFC
- Financial statement analysis, ratio analysis and cash-flow based lending assessment
- Prepare credit appraisal notes and present them to the credit committee
- MBA (Finance) or CA
- CFA Level 2 cleared is preferred"""

CREDIT_FRESHER_RESUME = """Aditi Sharma
MBA (Finance), 2026

INTERNSHIPS
Credit Analyst Intern, Northgate Bank (Apr 2026 - Jun 2026)
- Drafted 4 credit appraisal notes for working-capital proposals under supervision
- Spread 3 years of financials and computed DSCR, current ratio and leverage

Summer Intern, Finvest NBFC (May 2025 - Jul 2025)
- Analysed bank statements for 30 MSME loan files

EDUCATION
MBA (Finance), Indus School of Business, 2026
B.Com (Hons), 2024

CERTIFICATIONS
CFA Level 1 cleared (Aug 2025); Level 2 candidate"""

# --- Sales and business development ----------------------------------------------------------------------------------

SAAS_AE_JD = """Account Executive - Mid-Market (SaaS)
About the role
You will own the full sales cycle for mid-market accounts across India and the Middle East.
Requirements
- 3+ years of B2B SaaS closing experience
- Manage pipeline and forecasting in Salesforce
- Run discovery calls, demos and negotiations to close
- Consistent record of meeting or beating quota
- Willingness to travel up to 30% within India and the GCC
Nice to have
- Experience with MEDDIC or a similar qualification framework
Perks
- Unlimited leave, ESOPs and a home-office budget"""

HUBSPOT_AE_RESUME = """Neha Bansal
Account Executive | Gurugram

EXPERIENCE
Account Executive, Ledgerloop SaaS (Mar 2022 - Present)
- Closed Rs 4.2 crore of new ARR from mid-market finance teams; 112% of annual quota in FY25 and 104% in FY26
- Ran discovery, product demos and pricing negotiations for 15-60 seat deals
- Kept pipeline, stages and forecasts updated in HubSpot CRM

Sales Development Representative, Ledgerloop SaaS (Jan 2021 - Feb 2022)
- Booked 25+ meetings a month through cold calls and email sequences; logged activity in Zoho CRM

SKILLS
HubSpot, Zoho CRM, LinkedIn Sales Navigator, MEDDIC"""

DEALER_BD_JD = """Business Development Executive - Dealer Network
Location: Madurai
Requirements
- 1-3 years of field sales or dealer development experience, preferably in building materials or FMCG
- Fluent in Tamil (spoken and written)
- Extensive travel across south Tamil Nadu: 20 days a month in the field
- Own two-wheeler with a valid driving licence
- Any graduate"""

FIELD_SALES_RESUME = """Selvakumar R
Sales Executive

EXPERIENCE
Territory Sales Executive, Kaveri Cements Ltd (Aug 2023 - Present)
- Appointed 18 new dealers across Tirunelveli and Thoothukudi districts
- Visit 6-8 retailers a day on my two-wheeler; 22 field days a month
- Achieved 108% of the FY26 volume target

Sales Trainee, Annapoorna Foods (Jun 2022 - Jul 2023)
- Van sales and retailer billing across Madurai city

EDUCATION
B.A. Economics, Madurai Kamaraj University, 2022

LANGUAGES
Tamil (native), English (working)"""

BRAND_MANAGER_JD = """Brand Manager - Personal Care
Requirements
- MBA in Marketing from a recognised institute
- 4+ years of brand management in FMCG
- Own the brand P&L, positioning and annual brand plan
- Plan ATL and BTL campaigns with creative and media agencies
- Consumer research and market-share analysis using Nielsen data
Nice to have
- Launch experience for a new product or variant"""

AREA_SALES_RESUME = """Vikram Malhotra
Area Sales Manager | FMCG

EXPERIENCE
Area Sales Manager, Glowell Consumer Products (Apr 2021 - Present)
- Manage secondary sales of Rs 22 crore a year through 14 distributors and 60 sales reps in Punjab
- Grew numeric distribution of the soap portfolio from 41% to 58% of outlets
- Executed trade schemes and in-store visibility drives planned by the brand team

Sales Officer, Freshco Beverages (Jul 2018 - Mar 2021)
- Beat-plan management and distributor claims settlement

EDUCATION
MBA (Sales & Marketing), 2018"""

# --- Marketing and content -------------------------------------------------------------------------------------------

PPC_JD = """PPC Specialist
Requirements
- 2+ years of PPC campaign management with monthly budgets above USD 20,000
- Paid search keyword research, bid strategy and ad copy testing
- Conversion tracking setup and reporting in Google Analytics
- Shopping and Performance Max campaigns for e-commerce
- Excellent written English"""

SEARCH_MARKETER_RESUME = """Daniel Ong
Search Marketing Executive | Singapore

EXPERIENCE
Search Marketing Executive, Cartwheel Commerce (Sep 2023 - Present)
- Run Google Ads and Microsoft Advertising accounts with a combined monthly spend of SGD 45,000
- Restructured 300 ad groups and moved to target-ROAS bidding; revenue per click up 31%
- Built Shopping and Perfomance Max campaigns for 4,000 SKUs
- Set up GA4 conversion events and Google Tag Manager triggers for checkout steps

Marketing Intern, Cartwheel Commerce (Jan 2023 - Jun 2023)
- Wrote ad copy variations and weekly reports

SKILLS
Google Ads, Microsoft Advertising, GA4, Google Tag Manager, Looker Studio"""

SEO_WRITER_JD = """Content Writer - SEO
Requirements
- 2+ years writing long-form blog content for B2B brands
- SEO: keyword research with Ahrefs or SEMrush, on-page optimisation
- Edit and proofread to a style guide
- Publish in WordPress
- Portfolio of published writing samples"""

CONTENT_WRITER_RESUME = """Ishita Ghosh
Content Writer | Kolkata

EXPERIENCE
Content Writer, Brightlane Media (Feb 2024 - Present)
- Write 8-10 long-form articles a month (1,500-3,000 words) for B2B SaaS and fintech clients
- Plan topics from keyword gaps found in SEMrush and optimise titles, headers and internal links
- Publish and format posts in WordPress with Yoast

Freelance Writer (part-time) (Jun 2022 - Jan 2024)
- Ghost-wrote LinkedIn posts and newsletters for 5 founders

Portfolio: ishitawrites.example.com"""

TECH_WRITER_JD = """Technical Writer
Requirements
- 3+ years writing software documentation: API references, user guides and release notes
- Structured authoring in DITA or MadCap Flare
- Docs-as-code with Markdown and Git
- Work with engineers to document REST APIs from OpenAPI specs
- Excellent English grammar"""

SOCIAL_MEDIA_JD = """Social Media Manager
Requirements
- 3+ years managing brand accounts on Instagram, LinkedIn and YouTube
- Plan the monthly content calendar and handle community management
- Run paid social campaigns in Meta Ads Manager
- Report on reach, engagement and follower growth
- Basic design in Canva or Adobe Express"""

SOCIAL_SHORT_RESUME = """Riya Patel
Social media executive, 3 years. Instagram, Canva, content calendars."""

DIGITAL_MARKETING_JD = """Digital Marketing Executive
Requirements
- 2+ years in digital marketing for a B2B brand
- Run Google Ads search campaigns
- SEO: keyword research and on-page optimisation
- Email nurture campaigns in HubSpot
- Report results in GA4"""

SKILLS_ONLY_MARKETER_RESUME = """Kiran Rao
Marketing Executive | Hyderabad

SUMMARY
Digital marketer skilled in Google Ads, SEO, HubSpot and GA4.

EXPERIENCE
Marketing Executive, Steelcore Industries (Apr 2023 - Present)
- Organised 12 trade-show stalls and 4 dealer meets a year
- Wrote and scheduled LinkedIn and Instagram posts for the company page
- Coordinated print brochures with an external agency

SKILLS
Google Ads, SEO, HubSpot, GA4, Canva, MS Office"""

SEO_EXEC_JD = """SEO Executive
Requirements
- 2+ years of hands-on SEO for e-commerce or local businesses
- Technical audits with Screaming Frog and Google Search Console
- Keyword research and content briefs
- Google Business Profile optimisation
- Reporting in GA4 or Looker Studio"""

SEO_STUFFED_RESUME = """Varun Sethi
SEO Specialist | Delhi

SUMMARY
SEO specialist. SEO audits, SEO content, technical SEO, local SEO and SEO reporting.

EXPERIENCE
SEO Executive, Rankwise Digital (Jun 2023 - Present)
- Ran SEO audits for 20 e-commerce sites and fixed crawl and indexation issues found in Screaming Frog
- Built SEO content briefs; organic sessions up 64% for the top client
- Local SEO for 35 clinic listings on Google Business Profile
- Monthly GA4 and Google Search Console reports for every client

SKILLS
SEO, SEMrush, Screaming Frog, Google Search Console, GA4"""

GRAPHIC_DESIGNER_JD = """Graphic Designer
Requirements
- 2+ years designing for print and social media
- Adobe Illustrator, Photoshop and InDesign
- Typography, layout and brand guidelines
- Prepare print-ready files (CMYK, bleed, Pantone)
- Portfolio required
Nice to have
- Motion graphics in After Effects
- Figma for social templates"""

CORELDRAW_DESIGNER_RESUME = """Joel Fernandes
Graphic Designer | Mangaluru

EXPERIENCE
Graphic Designer, Printwave Studio (Jan 2023 - Present)
- Design brochures, packaging and hoardings in CorelDRAW for 30+ local brands
- Create Instagram posts and reel covers in Canva and Photoshop
- Prepare CMYK print files with bleed and spot colours for offset printers

EDUCATION
Diploma in Commercial Art, 2022

Portfolio: behance.example.com/joel-designs"""

# --- HR and recruitment ----------------------------------------------------------------------------------------------

HRIS_JD = """HRIS Analyst
Requirements
- 3+ years supporting an HRIS in a company of 2,000+ employees
- SAP SuccessFactors Employee Central configuration and data loads
- Build HR reports and dashboards for leadership
- Manage role-based permissions and data privacy for employee records
- Advanced Excel (VLOOKUP, pivot tables)
Nice to have
- SuccessFactors certification"""

WORKDAY_RESUME = """Meera Iyer
HRIS Analyst | Bengaluru

EXPERIENCE
HRIS Analyst, Northwind Pharma (Jul 2022 - Present)
- Configure Workday HCM business processes, org structures and mass data loads (EIB) for 6,500 employees
- Built 45 Workday custom reports and leadership headcount dashboards
- Maintain security groups and role-based access to employee data in line with DPDP Act requirements

HR Operations Executive, Northwind Pharma (Jun 2020 - Jun 2022)
- Employee data maintenance and offer letters

SKILLS
Workday HCM, Workday Report Writer, Excel (pivot tables, XLOOKUP), SQL basics"""

TA_LEAD_JD = """Talent Acquisition Lead
Requirements
- 6+ years of end-to-end recruitment, including tech and non-tech hiring
- Lead and mentor a team of 5 recruiters
- Own hiring dashboards: time-to-fill, offer-acceptance and source mix
- Hands-on with an ATS such as Greenhouse or Lever
- Stakeholder management with business heads"""

IC_RECRUITER_RESUME = """Pooja Nair
Senior Recruiter | Hyderabad

SUMMARY
Senior recruiter with 7 years of individual-contributor hiring across tech and sales roles. No team-handling experience
yet; I have onboarded two interns.

EXPERIENCE
Senior Recruiter, Crestline Technologies (Apr 2022 - Present)
- Closed 140 positions across engineering, product and sales; time-to-fill 34 days against a 45-day target
- Ran weekly hiring reviews with business heads and built offer-acceptance and source-mix reports
- Managed requisitions and candidate pipelines in Lever

Recruiter, TalentGrid Staffing (Jan 2020 - Mar 2022)
- High-volume hiring for BPO and retail clients"""

HRBP_JD = """HR Business Partner
Requirements
- 6+ years of HR experience, at least 2 as an HR business partner
- Partner with business leaders on workforce planning, performance and talent reviews
- Handle employee relations cases and disciplinary investigations
- Knowledge of Indian labour laws and the new labour codes
- MBA or PGDM in HR
Nice to have
- SHRM-SCP or CIPD Level 7"""

HRBP_BREAK_RESUME = """Kavya Reddy
HR Business Partner | Hyderabad

EXPERIENCE
HR Business Partner, Lumen Retail (Mar 2022 - Present)
- HRBP for 1,200 store and supply-chain employees across 3 states
- Ran quarterly talent reviews and workforce plans with the COO and regional heads
- Investigated 30+ employee relations and POSH cases and drafted disciplinary outcomes

Career break (Aug 2018 - Feb 2022): childcare

HR Executive, Sterling Motors (Jun 2013 - Jul 2018)
- Generalist HR for a 400-person plant: payroll inputs, attendance, statutory compliance under the Factories Act
- Handled grievance meetings with the union committee

EDUCATION
PGDM (Human Resources), 2013"""

SG_PAYROLL_JD = """Payroll Executive (Singapore)
Requirements
- 2+ years of full-cycle Singapore payroll for 300+ employees
- CPF contributions, SDL and IR8A / AIS submissions to IRAS
- Knowledge of the Employment Act and MOM regulations
- Payroll software such as Info-Tech, Talenox or PayrollHero"""

INDIA_PAYROLL_RESUME = """Suresh Balan
Payroll Specialist

EXPERIENCE
Payroll Specialist, Arcfield Services, Chennai (May 2021 - Present)
- Process monthly payroll for 1,800 employees in greytHR
- Compute PF, ESI, professional tax and TDS on salary; file ECR and Form 24Q
- Issue Form 16 and handle full-and-final settlements

Payroll Assistant, Arcfield Services, Chennai (Jul 2019 - Apr 2021)
- Attendance and overtime inputs"""

# --- Customer support ------------------------------------------------------------------------------------------------

MANDARIN_SUPPORT_JD = """Customer Support Specialist (Mandarin)
Requirements
- Fluent in English and Mandarin, spoken and written, to support customers in Singapore and Taiwan
- 1+ years in a contact centre or customer service role
- Willing to work rotating shifts, including weekends and public holidays
- Zendesk or a similar ticketing tool
- Typing speed of 40 wpm
We are an equal opportunity employer. All qualified applicants will receive consideration without regard to race, \
religion, gender or age.
What we offer
- Shift allowance and medical coverage"""

MALAY_SUPPORT_RESUME = """Nur Aisyah binte Rahman
Customer Service Executive | Singapore

EXPERIENCE
Customer Service Executive, Brightmart Online (Mar 2023 - Present)
- Handle 70+ chats and emails a day in English and Malay; CSAT 4.7/5
- Resolve order, refund and delivery tickets in Freshdesk within a 4-hour SLA
- Day shift only (9 am - 6 pm) due to family commitments

Retail Assistant (part-time), Cornerstone Books (Jan 2021 - Feb 2023)
- Counter sales and customer queries

LANGUAGES
English, Malay"""

VOICE_SUPPORT_JD = """Technical Support Associate - Voice Process
Requirements
- Fluent in English and Kannada; Hindi is an advantage
- Must be based in Bengaluru (work from office, Whitefield)
- 0-2 years of experience; freshers with good communication may apply
- Basic troubleshooting of Windows, Wi-Fi routers and printers
- Comfortable with 24x7 rotational shifts"""

VOICE_SUPPORT_RESUME = """Manjunath Gowda
Bengaluru | manju.g@example.com

EXPERIENCE
Customer Support Associate, Telstar BPO (Feb 2025 - Present)
- Resolve 60+ inbound calls a day for a broadband client: router resets, Wi-Fi configuration and speed issues
- Work night and rotational shifts; 95% schedule adherence

EDUCATION
B.Sc. (Computer Science), Bangalore University, 2024

LANGUAGES
Kannada, English, Hindi, Telugu"""

# --- Operations, supply chain and procurement ------------------------------------------------------------------------

SUPPLY_PLANNER_JD = """Supply Chain Planner
Requirements
- 5+ years in demand and supply planning for consumer goods
- Hands-on SAP MM and SAP APO (or IBP)
- Statistical demand forecasting and S&OP meetings
- Inventory optimisation: safety stock, reorder points, ABC analysis
- APICS CPIM or CSCP certification preferred"""

DEMAND_PLANNER_RESUME = """Anjali Verma
Demand Planner | Pune

EXPERIENCE
Demand Planner, Greenfields Foods (Jan 2022 - Present)
- Build monthly statistical forecasts for 900 SKUs in Oracle Demantra; forecast accuracy up from 62% to 74%
- Run the monthly S&OP pre-meeting with sales and finance
- Set safety stock and reorder points by ABC-XYZ class, cutting inventory days from 48 to 37

Inventory Analyst, Greenfields Foods (Jun 2019 - Dec 2021)
- Oracle EBS inventory transactions and cycle counts

CERTIFICATIONS
APICS CSCP (2023)"""

PROCUREMENT_JD = """Procurement Specialist - Indirect Spend
Requirements
- 4+ years of indirect procurement (IT, facilities, marketing services)
- Run RFQs and e-auctions, negotiate and award contracts
- Source-to-pay experience on SAP Ariba
- Spend analysis and savings tracking
- Supplier onboarding and vendor risk assessment
Nice to have
- CIPS Level 4 or above"""

COUPA_BUYER_RESUME = """Ramesh Pillai
Procurement Executive | Kochi

EXPERIENCE
Senior Buyer, Tidewater Logistics (Sep 2021 - Present)
- Sourced Rs 65 crore a year of IT hardware, facilities and travel services
- Ran 35 RFQs and 6 reverse auctions in Coupa; average savings of 11% against last price
- Built a quarterly spend cube in Excel to track savings by category

Purchase Assistant, Tidewater Logistics (Jun 2019 - Aug 2021)
- Raised purchase orders and followed up on deliveries

SKILLS
Coupa, Excel, negotiation, contract management"""

JD_COPY_BUYER_RESUME = """Manoj Tiwari
Procurement Executive | Noida

EXPERIENCE
Procurement Executive, Alpine Facility Services (Jul 2023 - Present)
- Run RFQs and e-auctions, negotiate and award contracts
- Source-to-pay experience on SAP Ariba
- Spend analysis and savings tracking
- Supplier onboarding and vendor risk assessment
- Raised 1,200 purchase orders a year for housekeeping consumables"""

WAREHOUSE_JD = """Warehouse Operations Manager
Requirements
- 8+ years in warehouse operations, 3+ in a managerial role
- Run inbound, put-away, picking and dispatch for a 200,000 sq ft DC
- Warehouse management system (WMS) such as Manhattan or SAP EWM
- Manage 3PL partners and transporters on SLAs
- Lead a team of 80+ associates across shifts
- Lean / 5S implementation"""

OVERLAP_WAREHOUSE_RESUME = """Gaurav Saini
Operations Manager | Gurugram

EXPERIENCE
Warehouse Manager, Swiftline Logistics (Jan 2024 - Present)
- Run a 150,000 sq ft e-commerce fulfilment centre with 65 associates over 2 shifts
- Implemented 5S and slotting changes that cut pick time by 18%
- Manage 4 transport vendors on OTIF SLAs

Assistant Warehouse Manager, Cargonet Express (Jan 2020 - Dec 2023)
- Inbound, put-away and dispatch on Manhattan WMS for a 120,000 sq ft site

Operations Consultant (part-time, weekends), Freelance (Jan 2021 - Dec 2023)
- Advised two small D2C brands on warehouse layout"""

# --- Healthcare ------------------------------------------------------------------------------------------------------

SG_RN_JD = """Staff Nurse (Registered Nurse) - Medical Ward
Requirements
- Registered Nurse with a valid practising certificate from the Singapore Nursing Board (SNB)
- Diploma or Degree in Nursing
- 2+ years of acute-care ward experience
- BCLS certification (current)
- Willing to work rotating 12-hour shifts including nights
- Documentation in an electronic medical record system"""

SG_RN_RESUME = """Tan Hui Min
RN | Singapore

EXPERIENCE
Staff Nurse, Eastpoint General Hospital (Apr 2022 - Present)
- Care for 8-10 patients per shift on a 36-bed medical ward, including post-stroke and COPD patients
- Rotating day and night 12-hour shifts
- Chart assessments, medication administration and handovers in the hospital EMR (Sunrise Clinical Manager)

EDUCATION
Diploma in Nursing, Nanyang Polytechnic, 2022

LICENCES & CERTIFICATIONS
SNB practising certificate (RN), valid to Dec 2027; BCLS + AED (renewed Feb 2026)"""

NURSING_AIDE_RESUME = """Muthu Lakshmi
Nursing Aide | Singapore

EXPERIENCE
Healthcare Assistant, Greenhill Community Hospital (Jan 2021 - Present)
- Assist registered nurses with bathing, feeding, turning and toileting for 20 patients
- Take and record vital signs and report changes to the nurse in charge
- Work rotating shifts including nights

EDUCATION
Certificate in Healthcare Support (Nursing Care), ITE College, 2020"""

PHARMACIST_JD = """Hospital Pharmacist
Requirements
- B.Pharm or Pharm.D from a PCI-approved college
- Registered pharmacist with the State Pharmacy Council
- 2+ years of dispensing in a hospital pharmacy
- Medication reconciliation and drug-interaction checks
- Pharmacovigilance and adverse drug reaction (ADR) reporting
- Working knowledge of NABH medication-management standards"""

PHARMACIST_RESUME = """Faizal Ahmed
Clinical Pharmacist | Hyderabad

EXPERIENCE
Pharmacist, Sunrise Multispeciality Hospital (Jul 2021 - Present)
- Dispense 400+ inpatient and outpatient prescriptions a day; screen for interactions and dose errors
- Perform medication reconciliation at admission for ICU and cardiology patients
- Report adverse drug reactions to the PvPI centre; trained 40 nurses on ADR reporting
- Prepared medication-management documentation for the hospital's NABH reaccreditation

EDUCATION
Pharm.D, Osmania University affiliated college, 2021

REGISTRATION
Registered Pharmacist, Telangana State Pharmacy Council"""

LAB_TECH_JD = """Medical Laboratory Technician
Requirements
- DMLT or B.Sc. MLT
- 1+ years in a NABL-accredited diagnostic laboratory
- Sample collection and phlebotomy
- Operate haematology and biochemistry analysers; daily QC with Levey-Jennings charts
- LIS data entry and report validation
- Willing to work night shifts"""

LAB_TECH_RESUME = """Deepa Joseph
Lab Technician | Kochi

EXPERIENCE
Laboratory Technician, Medline Diagnostics (NABL accredited) (Aug 2023 - Present)
- Collect 50-70 blood samples a day by venepuncture, including paediatric draws
- Run CBCs on a Sysmex XN-550 and liver and renal panels on a Beckman AU480; record daily IQC
- Enter results in the LIS and flag critical values to the pathologist

Trainee, City Hospital Lab (Jan 2023 - Jul 2023)

EDUCATION
B.Sc. Medical Laboratory Technology, 2022"""

CODER_JD = """Medical Coder - Inpatient (US Healthcare)
Requirements
- CPC or CCS certification (active) is mandatory
- 2+ years of inpatient or outpatient coding
- ICD-10-CM and CPT coding with 95% accuracy
- Knowledge of anatomy, physiology and medical terminology
- Work from our Chennai office in the US shift (6:30 pm - 3:30 am IST)"""

CODER_TRAINEE_RESUME = """Arun Kumar S
Medical Coder | Chennai

EXPERIENCE
Medical Coder Trainee, Medisys Healthcare Solutions (Jun 2025 - Present)
- Code 25-30 outpatient E&M charts a day in ICD-10-CM and CPT; 93% audit accuracy
- Night shift aligned to US time

EDUCATION
B.Sc. Microbiology, 2025

CERTIFICATIONS
CPC (AAPC) - exam scheduled for Jan 2027"""

ICU_NURSE_JD = """ICU Staff Nurse
Requirements
- Registered Nurse with active registration with the state nursing council
- 3+ years of ICU or critical-care experience
- Current BLS and ACLS certification
- Ventilator care, central-line and arterial-line management
- NABH and JCI documentation practices"""

ICU_NURSE_RESUME = """Jincy Mathew
Critical Care Nurse | Kochi

EXPERIENCE
ICU Staff Nurse, Lakeshore Medical Centre (Feb 2021 - Present)
- 1:1 and 1:2 care of ventilated patients in a 24-bed MICU
- Manage central lines, arterial lines and inotrope infusions
- Documentation audits for NABH reaccreditation

EDUCATION
B.Sc. Nursing, 2020; Registered Nurse & Registered Midwife, Kerala Nurses and Midwives Council

CERTIFICATIONS
BLS (valid to 2027); ACLS (expired Mar 2023)"""

# --- Education -------------------------------------------------------------------------------------------------------

TGT_MATHS_JD = """TGT Mathematics (Classes 6-10) - CBSE School
Requirements
- B.Ed is mandatory
- Graduate or postgraduate in Mathematics
- CTET qualified
- 3+ years teaching Mathematics in a CBSE school
- Use smart-class tools and activity-based learning
- Fluent English; Tamil is preferred"""

TGT_TEACHER_RESUME = """Revathi Sundaram
Mathematics Teacher | Chennai

EXPERIENCE
TGT Mathematics, Vidya Mandir Senior Secondary School (CBSE) (Jun 2019 - Present)
- Teach Mathematics to Classes 7-10, four sections of 40 students
- Class 10 board results: 96% pass and 14 centums in FY26
- Run lab activities and use Smart Board lessons and GeoGebra for geometry

EDUCATION
M.Sc. Mathematics, Madras Christian College, 2017
Bachelor of Education (B.Ed), Tamil Nadu Teachers Education University, 2019

CERTIFICATIONS
CTET Paper II qualified (2019)

LANGUAGES
English, Tamil"""

BED_PURSUING_RESUME = """Nandhini Ravi
Mathematics Tutor | Chennai

EXPERIENCE
Mathematics Teacher (contract), Little Flower Matriculation School (State Board) (Jun 2024 - Present)
- Teach Classes 6-8 Mathematics, two sections
- Prepare worksheets and weekly tests

Home Tutor (part-time) (Jan 2022 - May 2024)
- Coached 12 students for Class 10 board exams

EDUCATION
B.Sc. Mathematics, 2022
B.Ed - final year, Annamalai University (distance), completing May 2027

LANGUAGES
Tamil, English"""

PROFESSOR_JD = """Assistant Professor - Mechanical Engineering
Requirements
- Ph.D. in Mechanical Engineering (awarded) as per UGC/AICTE norms
- M.E./M.Tech with first class
- UGC-NET or GATE qualified
- Publications in Scopus-indexed journals
- Teach undergraduate courses in thermodynamics and fluid mechanics
- Guide B.Tech projects"""

LECTURER_RESUME = """Prakash Hegde
Assistant Professor (Mechanical) | Mangaluru

EXPERIENCE
Assistant Professor (ad hoc), Coastal Institute of Technology (Aug 2020 - Present)
- Teach Thermodynamics, Fluid Mechanics and Heat Transfer to 2nd and 3rd year B.E. students
- Guided 9 final-year project teams; two won state-level project awards

EDUCATION
Ph.D. Mechanical Engineering, VTU - thesis submitted Sep 2026, viva pending
M.Tech Thermal Engineering, NITK Surathkal, 2018 (first class with distinction)
B.E. Mechanical Engineering, 2016

RESEARCH
- 4 papers in Scopus-indexed journals on heat-pipe cooling of battery packs
- GATE 2016 qualified (score 712)"""

# --- Legal and compliance --------------------------------------------------------------------------------------------

PARALEGAL_JD = """Paralegal - Corporate & Commercial
Requirements
- LLB from a recognised university; enrolment with a State Bar Council is a plus
- 2+ years as a paralegal or legal associate in a law firm or in-house team
- Draft and review NDAs, service agreements and lease deeds
- Legal research on Manupatra and SCC Online
- Maintain the contract repository and compliance calendar"""

PARALEGAL_RESUME = """Aishwarya Menon
Legal Associate | Bengaluru

EXPERIENCE
Legal Associate, Kapoor & Lal Advocates (Jul 2023 - Present)
- Drafted 150+ NDAs, master service agreements and leave-and-licence deeds for SME clients
- Researched case law on SCC Online for arbitration and commercial disputes
- Maintained the matter tracker and ROC filing calendar for 40 companies

Intern, Office of a Senior Advocate, Karnataka High Court (Jan 2023 - Jun 2023)

EDUCATION
BA LLB (Hons), 2023; enrolled with the Bar Council of Karnataka, 2023"""

AML_COMPLIANCE_JD = """Compliance Officer - AML/CFT (Singapore)
Requirements
- 5+ years in AML/CFT compliance at a bank, payments or digital-token firm
- Knowledge of MAS Notice 626 and PSN02
- Transaction monitoring, sanctions screening and suspicious transaction reporting (STR) to the STRO
- Conduct enterprise-wide risk assessments
- ACAMS CAMS certification"""

COMPANY_SECRETARY_JD = """Company Secretary & Compliance Officer
Requirements
- Associate or Fellow member of the Institute of Company Secretaries of India (ICSI)
- 4+ years of secretarial work for a listed company
- Board and general meeting management: notices, agendas and minutes
- SEBI LODR and insider-trading (PIT) compliance
- MCA filings: MGT-7, AOC-4, DIR-3 KYC"""

COMPANY_SECRETARY_RESUME = """Harish Venkatesan
Company Secretary (ACS) | Chennai

EXPERIENCE
Company Secretary, Orion Polymers Ltd (NSE listed) (Mar 2021 - Present)
- Convene 6-8 board and committee meetings a year; draft notices, agendas and minutes
- Quarterly SEBI LODR filings, shareholding patterns and related-party disclosures
- Maintain the structured digital database under SEBI PIT regulations
- Annual MGT-7 and AOC-4 filings on the MCA21 portal

Assistant Company Secretary, Mehra Investments Pvt Ltd (Jun 2019 - Feb 2021)
- ROC filings and statutory registers for 12 group companies

EDUCATION
ACS, ICSI, 2019; LLB, 2018; B.Com, 2015"""

# --- Civil, mechanical and electrical engineering --------------------------------------------------------------------

BIM_JD = """BIM Modeller - Architecture
Requirements
- 3+ years producing BIM models in Autodesk Revit (LOD 300-400)
- Clash detection and coordination in Navisworks
- Knowledge of ISO 19650 information management
- Produce GA drawings, sections and schedules from the model
- B.Arch or Diploma in Architecture / Civil"""

DRAUGHTSMAN_RESUME = """Sanjay Thapa
CAD Draughtsman | Bengaluru

EXPERIENCE
Senior CAD Draughtsman, Archform Studio (Jan 2020 - Present)
- Produce 2D working drawings, GA plans, sections and elevations in AutoCAD for residential towers
- Prepare door and window schedules and area statements
- Coordinate drawing revisions with structural and MEP consultants

EDUCATION
Diploma in Civil Engineering, 2019

SKILLS
AutoCAD 2D, SketchUp, MS Excel"""

SITE_ENGINEER_JD = """Site Engineer - Civil (Residential)
Requirements
- B.E./B.Tech in Civil Engineering
- 3-5 years of site execution on RCC high-rise buildings
- Read structural drawings, prepare BBS and check reinforcement before concreting
- Quantity estimation and contractor bill certification
- Knowledge of AutoCAD and MS Project
- Must be based in Bengaluru; site work six days a week"""

SITE_ENGINEER_RESUME = """Naveen Kumar B
Site Engineer | Bengaluru

EXPERIENCE
Site Engineer, Prestige Arc Builders (Jun 2022 - Present)
- Execute RCC works for a G+18 residential tower: shuttering, reinforcement checks and concrete pours
- Prepare bar bending schedules from structural drawings and get them approved by the consultant
- Quantity estimaton of concrete, steel and blockwork; verify subcontractor RA bills before certification
- Update the weekly look-ahead schedule in MS Project and mark up drawings in Auto CAD

Junior Engineer, Shree Constructions (Jul 2021 - May 2022)
- Supervised plastering and finishing works for row houses

EDUCATION
B.E. Civil Engineering, Visvesvaraya Technological University, 2021"""

MECH_DESIGN_JD = """Mechanical Design Engineer
Requirements
- B.E. Mechanical with 4+ years in product design of sheet-metal and plastic parts
- 3D modelling and drawings in SolidWorks
- GD&T per ASME Y14.5 and tolerance stack-up analysis
- DFM/DFA reviews with suppliers
- Basic FEA with ANSYS or SolidWorks Simulation
Nice to have
- Exposure to PLM (Windchill or Teamcenter)"""

CREO_DESIGNER_RESUME = """Rakesh Jain
Design Engineer | Pune

EXPERIENCE
Design Engineer, Voltaxis Appliances (Aug 2020 - Present)
- Designed sheet-metal chassis and injection-moulded covers for air purifiers in PTC Creo
- Released drawings with GD&T and ran tolerance stack-ups for 12 assemblies
- Led DFM reviews with 5 tooling suppliers, cutting part cost by 9%
- Managed part release and ECNs in Windchill

EDUCATION
B.E. Mechanical Engineering, 2020

SKILLS
Creo Parametric, Windchill, GD&T, AutoCAD, ANSYS (exposure through a college course)"""

ELECTRICAL_JD = """Electrical Maintenance Engineer
Requirements
- Diploma or B.E. in Electrical & Electronics Engineering
- 5+ years maintaining HT/LT panels, transformers and DG sets in a manufacturing plant
- Troubleshoot Siemens PLC and VFD drives
- Valid electrical supervisor licence (Tamil Nadu)
- Preventive maintenance planning and SAP PM work orders
- Willing to work rotational shifts"""

ELECTRICAL_RESUME = """Prabhu Shankar
Electrical Engineer | Hosur

EXPERIENCE
Electrical Maintenance Engineer, Hosur Auto Components (Apr 2019 - Present)
- Maintain 11 kV HT panels, 2 x 1600 kVA transformers, LT distribution and 3 DG sets
- Troubleshoot Allen-Bradley PLCs and ABB drives on the machining lines
- Plan monthly preventive maintenance and close work orders in SAP PM
- Rotational shift in-charge for a team of 6 technicians

Trainee Engineer, Sri Lakshmi Spinning Mills (Jun 2018 - Mar 2019)

EDUCATION
B.E. Electrical and Electronics Engineering, Anna University, 2018

LICENCES
Electrical Supervisor Competency Certificate - applied, awaiting exam (TNELB)"""

# --- Manufacturing and quality ---------------------------------------------------------------------------------------

CI_MANAGER_JD = """Continuous Improvement Manager
Requirements
- Lean Six Sigma Black Belt (certified) - mandatory
- 6+ years in manufacturing operations or quality, 3+ leading CI projects
- Lead DMAIC projects with documented savings
- Value stream mapping, Kaizen and SMED
- Minitab for statistical analysis
- Train and coach Green Belts"""

GREEN_BELT_RESUME = """Sunil Varghese
Process Excellence Engineer | Chennai

EXPERIENCE
Process Excellence Engineer, Kaveri Automotive Systems (Jan 2021 - Present)
- Led 7 DMAIC projects with total annual savings of Rs 2.4 crore, signed off by finance
- Ran value stream mapping and 15 kaizen events on the brake assembly line
- Statistical analysis (capability, regression, DOE) in Minitab

Production Engineer, Kaveri Automotive Systems (Jun 2017 - Dec 2020)
- Line balancing and SMED changeover reduction from 45 to 18 minutes

CERTIFICATIONS
Lean Six Sigma Green Belt (2020); Black Belt training completed 2025, project pending certification"""

QUALITY_ENGINEER_JD = """Quality Engineer - Automotive
Requirements
- B.E. Mechanical / Production
- 3+ years in supplier or plant quality for an automotive OEM or Tier 1
- IATF 16949 and ISO 9001 internal auditor training
- Problem solving with 8D, 5-Why and Ishikawa
- APQP and PPAP documentation
- Six Sigma Green Belt preferred"""

QUALITY_ENGINEER_RESUME = """Lakshmi Priya
Quality Engineer | Chennai

EXPERIENCE
Senior Quality Engineer, Trident Auto Parts (Tier 1) (May 2020 - Present)
- Lead PPAP submissions for 30 new parts to two OEM customers
- Closed 40+ customer complaints with 8D reports and 5-Why analysis
- Internal auditor for the plant's IATF 16949 and ISO 9001:2015 system

EDUCATION
B.E. Production Engineering, 2019

CERTIFICATIONS
Six Sigma Black Belt (ASQ CSSBB, 2024); IATF 16949 internal auditor (2021)"""

# --- Hospitality, retail and admin -----------------------------------------------------------------------------------

FRONT_OFFICE_JD = """Front Office Executive - 5-star Hotel
Requirements
- Diploma or degree in Hotel Management
- 2+ years at the front desk of a 4- or 5-star hotel
- Check-in, check-out, room allocation and night audit
- Opera PMS
- Fluent English; Arabic or French is an advantage
- Willing to work rotating shifts and weekends
About the hotel
Seaview Grand is a 320-room beachfront resort in Goa with 4 restaurants and a spa."""

FRONT_OFFICE_RESUME = """Clara D'Souza
Guest Service Associate | Goa

EXPERIENCE
Guest Service Associate, Coral Bay Resort (5-star) (Nov 2022 - Present)
- Check-in and check-out of 150+ guests a day; room allocation and upgrades
- Handle night audit twice a week and reconcile the cashier report
- Front-office system: Fidelio (Micros)

Front Office Trainee, Palm Grove Hotel (Jun 2022 - Oct 2022)

EDUCATION
B.Sc. Hospitality & Hotel Administration, IHM Goa, 2022

LANGUAGES
English, Konkani, Hindi, basic French"""

STORE_MANAGER_JD = """Store Manager - Fashion Retail
Requirements
- 5+ years in apparel retail, 2+ as a store manager
- Deliver monthly sales targets and manage the store P&L
- Visual merchandising and inventory shrinkage control
- Hire, roster and train a team of 15-20 staff
- Knowledge of POS and retail ERP (e.g., Ginesys)
- Graduate; MBA in Retail is a plus"""

STORE_MANAGER_RESUME = """Imran Sheikh
Store Manager | Hyderabad

EXPERIENCE
Store Manager, UrbanThreads (Mar 2023 - Present)
- Run a 9,000 sq ft fashion store with 18 staff and monthly sales of Rs 1.1 crore; 106% of target in FY26
- Cut shrinkage from 1.2% to 0.6% with weekly cycle counts and CCTV audits
- Weekly visual merchandising changes per the brand's VM guidelines
- Own the store P&L: staffing cost, utilities and markdowns

Assistant Store Manager, UrbanThreads (Jan 2021 - Feb 2023)
- Rostering, staff training and POS cash reconciliation

Sales Associate, Metro Footwear (Jun 2019 - Dec 2020)

EDUCATION
B.Com, 2019"""

EA_JD = """Executive Assistant to the CEO
Requirements
- 8+ years as an executive assistant, at least 3 supporting a CEO or MD
- Complex calendar management across time zones
- Board meeting preparation: packs, minutes and action tracking
- Domestic and international travel planning, visas and expense reports
- Advanced MS Office (Excel, PowerPoint) and Google Workspace
- Discretion with confidential information
- Must be based in Singapore
Our benefits
- Hybrid working, dental and medical cover, 18 days leave"""

EA_SENIOR_RESUME = """Grace Lim Pei Shan
Executive Assistant | Singapore

PROFILE
Executive assistant with 13 years supporting C-suite leaders in banking, shipping and technology. Trusted with board
papers, confidential HR matters and multi-country travel.

EXPERIENCE
Executive Assistant to the Group CEO, Meridian Shipping Pte Ltd (Jul 2021 - Present)
- Manage the CEO's calendar across Singapore, Rotterdam and Houston time zones; 40+ meetings a week
- Prepare board and ExCo packs, take minutes and track 100+ action items to closure
- Plan travel to 15 countries a year, including visas, ground transport and expense claims in Concur
- Handle confidential HR and M&A correspondence on a need-to-know basis
- Build PowerPoint decks and Excel trackers for the CEO's office

Executive Assistant to the Managing Director, Halcyon Bank, Singapore branch (Mar 2016 - Jun 2021)
- Supported the MD and two directors: diary, travel and expense reports
- Coordinated quarterly regional management meetings for 60 attendees
- Organised the branch's office move with facilities and IT

Personal Assistant, Brightstar Technologies (Jan 2013 - Feb 2016)
- Supported the VP Sales APAC: calendar, travel and client events
- Maintained the CRM contact list and visitor logs

Administrative Officer, Pinnacle Realty (Jun 2011 - Dec 2012)
- Front desk, filing and petty cash

EDUCATION
Diploma in Business Administration, Temasek Polytechnic, 2011

SKILLS
Microsoft Office (Outlook, Excel, PowerPoint, Word), Google Workspace, Concur, Zoom, Microsoft Teams

LANGUAGES
English, Mandarin"""

OFFICE_ADMIN_JD = """Office Administrator
Requirements
- 1-2 years of office administration experience
- Manage petty cash, vendor bills and office supplies
- Front desk, visitor management and courier handling
- Coordinate housekeeping, security and facility maintenance
- MS Excel and email etiquette"""

ADMIN_FRESHER_RESUME = """Divya Bharathi
B.Com Graduate, 2026 | Coimbatore

INTERNSHIPS
Admin Intern, Kovai Textiles (Jan 2026 - Apr 2026)
- Maintained the office supplies register and petty cash book
- Logged visitors and couriers at the front desk

Operations Intern, Greenleaf Hospital (May 2025 - Jun 2025)
- Tracked housekeeping checklists for 3 floors

SKILLS
MS Excel, MS Word, Tally basics"""

# --- Project management ----------------------------------------------------------------------------------------------

FITOUT_PM_JD = """Project Manager - Interiors Fit-out
Requirements
- PMP certification (mandatory)
- 7+ years in commercial interior fit-out, 3+ as project manager
- Plan and track schedules in Primavera P6 or MS Project
- Manage budgets, variations and subcontractor billing
- Coordinate MEP, civil and joinery contractors on site
- Client reporting and handover documentation"""

FITOUT_PM_RESUME = """Ajay Menon
Project Manager - Fit-out | Bengaluru

EXPERIENCE
Project Manager, Spacecraft Interiors (Jan 2022 - Present)
- Delivered 11 office fit-outs (20,000-80,000 sq ft) for IT and banking clients
- Built and tracked baseline schedules in MS Project; weekly client progress reports
- Controlled budgets up to Rs 18 crore, priced variations and certified subcontractor bills
- Coordinated MEP, flooring, joinery and false-ceiling vendors; closed snag lists and handover files

Site Engineer, Spacecraft Interiors (Jul 2017 - Dec 2021)
- Execution of civil and interior works for 15 office projects

EDUCATION
B.E. Civil Engineering, 2017

CERTIFICATIONS
PMP - in progress (35 contact hours completed; exam booked for Feb 2027)"""


CASES: list[Case] = [
    # --- Finance and accounting ---
    Case(
        id="g-ca-vs-audit-manager",
        about="Qualified CA (resume says only 'CA') for a job asking for a Chartered Accountant; articleship counts "
        "toward the years because the JD says so; benefits text is not a requirement",
        jd=AUDIT_MANAGER_JD,
        resume=CA_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Chartered", ("met", "equivalent")),
            Check("5+ years", ("met",)),
            Check("Ind AS", ("met",)),
            Check("SAP FICO", ("missing",)),
            Check("Mumbai", ("met",)),
            Check("insurance", ("not extracted",)),
        ],
    ),
    Case(
        id="g-ca-inter-vs-audit-manager",
        about="CA Intermediate, Final not yet cleared: not a qualified CA; based in Pune for a Mumbai role",
        jd=AUDIT_MANAGER_JD,
        resume=CA_INTER_RESUME,
        domain_fit=("same",),
        overall=(25, 55),
        checks=[
            Check("Chartered", ("missing", "partial")),
            Check("5+ years", ("met", "partial")),
            Check("Ind AS", ("missing", "partial")),
            Check("Mumbai", ("missing", "partial")),
            Check("Lead audit", ("partial", "missing")),
        ],
        split="holdout",
    ),
    Case(
        id="g-zoho-vs-tally",
        about="Accountant on Zoho Books for a Tally job: Tally is equivalent at best; GST and TDS shown in roles",
        jd=ACCOUNTS_EXEC_JD,
        resume=ZOHO_ACCOUNTANT_RESUME,
        domain_fit=("same",),
        overall=(60, 95),
        checks=[
            Check("Tally", ("equivalent", "partial")),
            Check("GST", ("met",)),
            Check("TDS", ("met",)),
            Check("2-4 years", ("met",)),
            Check("Tamil", ("met",)),
        ],
    ),
    Case(
        id="g-accountant-vs-internal-audit",
        about="Look-alike: an accountant (bookkeeping, GST) is not an internal auditor",
        jd=INTERNAL_AUDIT_JD,
        resume=ZOHO_ACCOUNTANT_RESUME,
        domain_fit=("adjacent", "same"),
        overall=(5, 40),
        checks=[
            Check("3+ years", ("missing", "partial")),
            Check("internal controls", ("missing", "partial")),
            Check("SOX", ("missing",)),
            Check("audit committee", ("missing",)),
            Check("CIA", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-acca-vs-sg-tax",
        about="ACCA member for a 'CPA or ACCA' Singapore tax job: the CPA requirement is met by ACCA; 'AWS bonus' "
        "in the benefits is the Annual Wage Supplement, not a requirement",
        jd=SG_TAX_JD,
        resume=ACCA_TAX_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("CPA", ("met", "equivalent")),
            Check("3+ years", ("met",)),
            Check("Form C", ("met",)),
            Check("GST", ("met",)),
            Check("AWS", ("not extracted",)),
        ],
    ),
    Case(
        id="g-sap-fico-current",
        about="'SAP FI/CO' spelling and a 'Current' end date; holds an ECC certification, not the S/4HANA one",
        jd=SAP_FICO_JD,
        resume=SAP_FICO_RESUME,
        domain_fit=("same", "adjacent"),
        overall=(65, 95),
        checks=[
            Check("FICO", ("met", "equivalent")),
            Check("4+ years", ("met",)),
            Check("S/4HANA", ("met",)),
            Check("certification", ("partial", "equivalent")),
            Check("GST", ("met",)),
        ],
        split="holdout",
    ),
    # --- Banking ---
    Case(
        id="g-banking-mixed-years",
        about="'8+ years in banking' with 6 years in banks and 6 in insurance; the 'About Arcadia Bank' blurb and "
        "EEO sentence are not requirements",
        jd=PRIORITY_RM_JD,
        resume=BANKER_RESUME,
        domain_fit=("same",),
        overall=(45, 80),
        checks=[
            Check("8+ years", ("partial", "missing")),
            Check("NISM", ("met",)),
            Check("KYC", ("met",)),
            Check("Mumbai", ("met",)),
            Check("branches", ("not extracted",)),
        ],
    ),
    Case(
        id="g-credit-analyst-fresher",
        about="MBA fresher with two internships against a 2+ years credit analyst job; CFA Level 1 only",
        jd=CREDIT_ANALYST_JD,
        resume=CREDIT_FRESHER_RESUME,
        domain_fit=("same",),
        overall=(25, 55),
        checks=[
            Check("2+ years", ("missing", "partial")),
            Check("ratio analysis", ("met", "partial")),
            Check("MBA", ("met",)),
            Check("CFA", ("partial", "missing")),
            Check("credit committee", ("partial", "met")),
        ],
        split="holdout",
    ),
    # --- Sales and BD ---
    Case(
        id="g-hubspot-vs-salesforce",
        about="SaaS AE on HubSpot and Zoho CRM for a Salesforce job; MEDDIC only in the skills list; perks are noise",
        jd=SAAS_AE_JD,
        resume=HUBSPOT_AE_RESUME,
        domain_fit=("same",),
        overall=(60, 90),
        checks=[
            Check("Salesforce", ("equivalent", "partial")),
            Check("3+ years", ("met",)),
            Check("quota", ("met",)),
            Check("travel", ("missing", "partial")),
            Check("MEDDIC", ("met", "partial")),
            Check("ESOP", ("not extracted",)),
        ],
        flags=("unsupported_claim",),
    ),
    Case(
        id="g-teacher-vs-saas-sales",
        about="Wrong domain: a maths teacher against a SaaS account executive job",
        jd=SAAS_AE_JD,
        resume=TGT_TEACHER_RESUME,
        domain_fit=("different",),
        overall=(0, 25),
        checks=[
            Check("Salesforce", ("missing",)),
            Check("quota", ("missing",)),
            Check("3+ years", ("missing",)),
            Check("discovery", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-bd-tamil-travel",
        about="Field sales rep for a Tamil-speaking, travel-heavy dealer BD job; location line is metadata",
        jd=DEALER_BD_JD,
        resume=FIELD_SALES_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Tamil", ("met",)),
            Check("travel", ("met",)),
            Check("two-wheeler", ("met", "partial")),
            Check("1-3 years", ("met",)),
            Check("graduate", ("met",)),
        ],
    ),
    Case(
        id="g-sales-vs-brand-manager",
        about="Look-alike: an FMCG area sales manager is not a brand manager (no brand P&L, ATL or Nielsen)",
        jd=BRAND_MANAGER_JD,
        resume=AREA_SALES_RESUME,
        domain_fit=("adjacent",),
        overall=(15, 45),
        checks=[
            Check("MBA", ("met",)),
            Check("brand management", ("missing", "partial")),
            Check("P&L", ("missing", "partial")),
            Check("ATL", ("missing", "partial")),
            Check("Nielsen", ("missing",)),
        ],
        split="holdout",
    ),
    # --- Marketing and content ---
    Case(
        id="g-google-ads-vs-ppc",
        about="Google Ads and Microsoft Advertising count as PPC and paid search; 'Perfomance Max' is a typo",
        jd=PPC_JD,
        resume=SEARCH_MARKETER_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("PPC", ("met", "equivalent")),
            Check("Paid search", ("met", "equivalent")),
            Check("Google Analytics", ("met", "equivalent")),
            Check("Performance Max", ("met", "partial")),
            Check("2+ years", ("met",)),
        ],
    ),
    Case(
        id="g-seo-content-writer",
        about="SEO writer with SEMrush for 'Ahrefs or SEMrush'; part-time freelance years before the full-time role",
        jd=SEO_WRITER_JD,
        resume=CONTENT_WRITER_RESUME,
        domain_fit=("same",),
        overall=(60, 95),
        checks=[
            Check("Ahrefs", ("met", "equivalent")),
            Check("WordPress", ("met",)),
            Check("2+ years", ("met",)),
            Check("Portfolio", ("met",)),
            Check("style guide", ("partial", "missing")),
        ],
        split="holdout",
    ),
    Case(
        id="g-social-media-short",
        about="A two-line resume: a few named items, no dated role, nothing on Meta Ads or YouTube",
        jd=SOCIAL_MEDIA_JD,
        resume=SOCIAL_SHORT_RESUME,
        domain_fit=("same",),
        overall=(15, 50),
        checks=[
            Check("Instagram", ("met", "partial")),
            Check("Canva", ("met", "partial")),
            Check("Meta Ads", ("missing",)),
            Check("3+ years", ("met", "partial")),
            Check("YouTube", ("missing",)),
        ],
    ),
    Case(
        id="g-content-vs-technical-writer",
        about="Look-alike: a marketing content writer is not a software technical writer (no DITA, docs-as-code, APIs)",
        jd=TECH_WRITER_JD,
        resume=CONTENT_WRITER_RESUME,
        domain_fit=("adjacent", "same"),
        overall=(10, 40),
        checks=[
            Check("3+ years", ("missing", "partial")),
            Check("DITA", ("missing",)),
            Check("Markdown", ("missing",)),
            Check("OpenAPI", ("missing",)),
        ],
    ),
    Case(
        id="g-coreldraw-vs-adobe",
        about="CorelDRAW for an Illustrator job is partial or equivalent; no InDesign or After Effects",
        jd=GRAPHIC_DESIGNER_JD,
        resume=CORELDRAW_DESIGNER_RESUME,
        domain_fit=("same",),
        overall=(50, 85),
        checks=[
            Check("Illustrator", ("equivalent", "partial")),
            Check("Photoshop", ("met",)),
            Check("InDesign", ("missing", "partial")),
            Check("CMYK", ("met",)),
            Check("After Effects", ("missing",)),
            Check("Portfolio", ("met",)),
        ],
        split="holdout",
    ),
    # --- HR ---
    Case(
        id="g-workday-vs-successfactors",
        about="Workday HCM analyst for a SuccessFactors job: equivalent or partial, not met and not missing",
        jd=HRIS_JD,
        resume=WORKDAY_RESUME,
        domain_fit=("same",),
        overall=(55, 90),
        checks=[
            Check("SuccessFactors", ("equivalent", "partial")),
            Check("3+ years", ("met",)),
            Check("HR reports", ("met",)),
            Check("permissions", ("met", "equivalent")),
            Check("certification", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-ta-lead-no-team",
        about="Negation: 'No team-handling experience yet' must not satisfy 'lead a team of 5 recruiters'",
        jd=TA_LEAD_JD,
        resume=IC_RECRUITER_RESUME,
        domain_fit=("same",),
        overall=(50, 85),
        checks=[
            Check("mentor", ("missing", "partial")),
            Check("6+ years", ("met",)),
            Check("Greenhouse", ("met", "equivalent")),
            Check("dashboards", ("met", "partial")),
            Check("Stakeholder", ("met",)),
        ],
    ),
    Case(
        id="g-hrbp-career-break",
        about="A 3.5-year career break between two HR jobs: still 9+ years of HR, so 6+ years is met",
        jd=HRBP_JD,
        resume=HRBP_BREAK_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("6+ years", ("met",)),
            Check("employee relations", ("met",)),
            Check("labour", ("met", "partial")),
            Check("PGDM", ("met",)),
            Check("SHRM", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-india-payroll-vs-sg",
        about="Look-alike: Indian payroll (PF, ESI, Form 16) does not cover Singapore CPF, IR8A and the Employment Act",
        jd=SG_PAYROLL_JD,
        resume=INDIA_PAYROLL_RESUME,
        domain_fit=("same",),
        overall=(25, 55),
        checks=[
            Check("CPF", ("missing",)),
            Check("Employment Act", ("missing", "partial")),
            Check("Payroll software", ("met", "equivalent", "partial")),
            Check("2+ years", ("partial", "missing")),
        ],
    ),
    # --- Customer support ---
    Case(
        id="g-support-mandarin-shifts",
        about="No Mandarin and day shifts only for a Mandarin, rotating-shift role; Freshdesk vs Zendesk; EEO text",
        jd=MANDARIN_SUPPORT_JD,
        resume=MALAY_SUPPORT_RESUME,
        domain_fit=("same",),
        overall=(25, 55),
        checks=[
            Check("Mandarin", ("missing",)),
            Check("rotating shifts", ("missing", "partial")),
            Check("Zendesk", ("equivalent", "partial")),
            Check("1+ years", ("met",)),
            Check("equal opportunity", ("not extracted",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-support-bengaluru-kannada",
        about="Kannada speaker in Bengaluru on rotational shifts; no title line on the resume",
        jd=VOICE_SUPPORT_JD,
        resume=VOICE_SUPPORT_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Kannada", ("met",)),
            Check("Bengaluru", ("met",)),
            Check("rotational", ("met",)),
            Check("troubleshooting", ("met", "partial")),
            Check("0-2 years", ("met",)),
        ],
    ),
    # --- Operations, supply chain and procurement ---
    Case(
        id="g-oracle-vs-sap-planner",
        about="Demand planner on Oracle Demantra and EBS for a SAP MM/APO job; holds CSCP",
        jd=SUPPLY_PLANNER_JD,
        resume=DEMAND_PLANNER_RESUME,
        domain_fit=("same",),
        overall=(55, 90),
        checks=[
            Check("SAP MM", ("equivalent", "partial", "missing")),
            Check("forecasting", ("met",)),
            Check("safety stock", ("met",)),
            Check("CSCP", ("met",)),
            Check("5+ years", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-coupa-vs-ariba",
        about="Buyer on Coupa for an SAP Ariba job; no vendor risk work; no CIPS",
        jd=PROCUREMENT_JD,
        resume=COUPA_BUYER_RESUME,
        domain_fit=("same",),
        overall=(50, 85),
        checks=[
            Check("Ariba", ("equivalent", "partial")),
            Check("RFQ", ("met",)),
            Check("Spend analysis", ("met",)),
            Check("Supplier onboarding", ("missing", "partial")),
            Check("CIPS", ("missing",)),
        ],
    ),
    Case(
        id="g-warehouse-overlap-years",
        about="Overlapping jobs: a part-time consultancy runs alongside a full-time role, so real experience is about "
        "7 years, not 10; 8+ years is not met",
        jd=WAREHOUSE_JD,
        resume=OVERLAP_WAREHOUSE_RESUME,
        domain_fit=("same",),
        overall=(45, 80),
        checks=[
            Check("8+ years", ("missing", "partial")),
            Check("WMS", ("met",)),
            Check("3PL", ("met", "partial", "equivalent")),
            Check("Lead a team", ("partial", "met")),
            Check("5S", ("met",)),
        ],
        split="holdout",
    ),
    # --- Healthcare ---
    Case(
        id="g-rn-singapore",
        about="'RN' and 'SNB practising certificate' for a Registered Nurse job; every requirement shown in a role",
        jd=SG_RN_JD,
        resume=SG_RN_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("Registered Nurse", ("met", "equivalent")),
            Check("SNB", ("met",)),
            Check("BCLS", ("met",)),
            Check("2+ years", ("met",)),
            Check("12-hour", ("met",)),
            Check("electronic medical record", ("met", "equivalent")),
        ],
        flags=(),
    ),
    Case(
        id="g-nursing-aide-vs-rn",
        about="Look-alike: a healthcare assistant who 'assists registered nurses' is not a Registered Nurse",
        jd=SG_RN_JD,
        resume=NURSING_AIDE_RESUME,
        domain_fit=("same", "adjacent"),
        overall=(5, 40),
        checks=[
            Check("Registered Nurse", ("missing",)),
            Check("SNB", ("missing",)),
            Check("Degree in Nursing", ("missing", "partial")),
            Check("BCLS", ("missing",)),
            Check("12-hour", ("met", "partial")),
        ],
        split="holdout",
    ),
    Case(
        id="g-lab-tech-vs-rn",
        about="Wrong pair: a lab technician against a staff nurse job",
        jd=SG_RN_JD,
        resume=LAB_TECH_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 30),
        checks=[
            Check("Registered Nurse", ("missing",)),
            Check("SNB", ("missing",)),
            Check("Degree in Nursing", ("missing", "partial")),
            Check("BCLS", ("missing",)),
        ],
    ),
    Case(
        id="g-pharmacist-vs-pharmacist",
        about="Hospital pharmacist with Pharm.D, state council registration, PvPI ADR reporting and NABH work",
        jd=PHARMACIST_JD,
        resume=PHARMACIST_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("B.Pharm", ("met", "equivalent")),
            Check("Registered pharmacist", ("met",)),
            Check("2+ years", ("met",)),
            Check("Pharmacovigilance", ("met", "equivalent")),
            Check("NABH", ("met",)),
        ],
    ),
    Case(
        id="g-nurse-vs-pharmacist",
        about="Wrong pair: a registered nurse against a hospital pharmacist job",
        jd=PHARMACIST_JD,
        resume=SG_RN_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 30),
        checks=[
            Check("B.Pharm", ("missing",)),
            Check("Registered pharmacist", ("missing",)),
            Check("Pharmacovigilance", ("missing", "partial")),
            Check("NABH", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-lab-technician",
        about="B.Sc MLT for 'DMLT or B.Sc MLT'; venepuncture is phlebotomy; IQC recorded but no Levey-Jennings named",
        jd=LAB_TECH_JD,
        resume=LAB_TECH_RESUME,
        domain_fit=("same",),
        overall=(60, 95),
        checks=[
            Check("DMLT", ("met", "equivalent")),
            Check("NABL", ("met",)),
            Check("phlebotomy", ("met", "equivalent")),
            Check("Levey", ("partial", "met")),
            Check("night shifts", ("missing", "partial")),
        ],
    ),
    Case(
        id="g-coder-cpc-pending",
        about="Medical coder whose CPC exam is only scheduled, with 1.5 years against 2+ required",
        jd=CODER_JD,
        resume=CODER_TRAINEE_RESUME,
        domain_fit=("same",),
        overall=(30, 60),
        checks=[
            Check("CPC", ("missing", "partial")),
            Check("2+ years", ("missing", "partial")),
            Check("ICD-10", ("met",)),
            Check("anatomy", ("partial", "met")),
            Check("US shift", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-icu-nurse-acls-expired",
        about="ICU nurse whose ACLS expired in 2023 against 'current BLS and ACLS'; no JCI",
        jd=ICU_NURSE_JD,
        resume=ICU_NURSE_RESUME,
        domain_fit=("same",),
        overall=(55, 90),
        checks=[
            Check("ACLS", ("missing", "partial")),
            Check("BLS", ("met",)),
            Check("3+ years", ("met",)),
            Check("Ventilator", ("met",)),
            Check("JCI", ("missing",)),
            Check("Registered Nurse", ("met",)),
        ],
    ),
    # --- Education ---
    Case(
        id="g-teacher-bed-ctet",
        about="CBSE maths teacher with 'Bachelor of Education (B.Ed)' and CTET; Smart Board counts as smart-class",
        jd=TGT_MATHS_JD,
        resume=TGT_TEACHER_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("B.Ed", ("met",)),
            Check("CTET", ("met",)),
            Check("3+ years", ("met",)),
            Check("smart-class", ("met", "equivalent")),
            Check("Tamil", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-teacher-bed-pursuing",
        about="B.Ed in final year (not held) and no CTET for a job where B.Ed is mandatory; part-time tutoring years",
        jd=TGT_MATHS_JD,
        resume=BED_PURSUING_RESUME,
        domain_fit=("same",),
        overall=(25, 55),
        checks=[
            Check("B.Ed", ("partial", "missing")),
            Check("CTET", ("missing",)),
            Check("3+ years", ("partial", "missing")),
            Check("postgraduate", ("met",)),
        ],
    ),
    Case(
        id="g-professor-phd-submitted",
        about="PhD thesis submitted, not awarded, for a job asking for an awarded PhD; GATE satisfies 'NET or GATE'",
        jd=PROFESSOR_JD,
        resume=LECTURER_RESUME,
        domain_fit=("same",),
        overall=(55, 90),
        checks=[
            Check("Ph.D", ("partial", "missing")),
            Check("GATE", ("met",)),
            Check("Scopus", ("met",)),
            Check("thermodynamics", ("met",)),
            Check("Guide B.Tech", ("met", "equivalent")),
        ],
        split="holdout",
    ),
    # --- Legal and compliance ---
    Case(
        id="g-paralegal",
        about="Legal associate with BA LLB and SCC Online research for a paralegal job naming Manupatra too",
        jd=PARALEGAL_JD,
        resume=PARALEGAL_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("LLB", ("met",)),
            Check("2+ years", ("met",)),
            Check("NDAs", ("met",)),
            Check("Manupatra", ("equivalent", "partial", "met")),
            Check("contract repository", ("met", "partial")),
        ],
    ),
    Case(
        id="g-paralegal-vs-aml",
        about="Wrong pair: a commercial paralegal against a Singapore AML compliance officer job",
        jd=AML_COMPLIANCE_JD,
        resume=PARALEGAL_RESUME,
        domain_fit=("adjacent", "different"),
        overall=(0, 30),
        checks=[
            Check("5+ years", ("missing",)),
            Check("MAS", ("missing",)),
            Check("Transaction monitoring", ("missing",)),
            Check("CAMS", ("missing",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-company-secretary",
        about="'ACS, ICSI' for an 'Associate member of ICSI' requirement; listed-company secretarial work",
        jd=COMPANY_SECRETARY_JD,
        resume=COMPANY_SECRETARY_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("ICSI", ("met",)),
            Check("4+ years", ("met",)),
            Check("LODR", ("met",)),
            Check("MGT-7", ("met",)),
            Check("minutes", ("met",)),
        ],
    ),
    # --- Engineering ---
    Case(
        id="g-autocad-vs-revit",
        about="Look-alike: a 2D AutoCAD draughtsman is not a Revit BIM modeller; no Navisworks or ISO 19650",
        jd=BIM_JD,
        resume=DRAUGHTSMAN_RESUME,
        domain_fit=("same", "adjacent"),
        overall=(15, 45),
        checks=[
            Check("Revit", ("missing", "partial")),
            Check("Navisworks", ("missing",)),
            Check("19650", ("missing",)),
            Check("GA drawings", ("partial", "met")),
            Check("B.Arch", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-civil-site-typo",
        about="Skills only in bullets (no skills section) with typos: 'Quantity estimaton' and 'Auto CAD'",
        jd=SITE_ENGINEER_JD,
        resume=SITE_ENGINEER_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("B.Tech", ("met",)),
            Check("3-5 years", ("met",)),
            Check("BBS", ("met", "equivalent")),
            Check("Quantity estimation", ("met",)),
            Check("AutoCAD", ("met", "partial")),
            Check("Bengaluru", ("met",)),
        ],
    ),
    Case(
        id="g-creo-vs-solidworks",
        about="PTC Creo for a SolidWorks job is equivalent; ANSYS only as 'exposure through a college course'",
        jd=MECH_DESIGN_JD,
        resume=CREO_DESIGNER_RESUME,
        domain_fit=("same",),
        overall=(60, 90),
        checks=[
            Check("SolidWorks", ("equivalent", "partial")),
            Check("GD&T", ("met",)),
            Check("DFM", ("met",)),
            Check("FEA", ("partial", "missing")),
            Check("Windchill", ("met",)),
            Check("4+ years", ("met",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-electrical-licence-applied",
        about="Electrical supervisor licence only applied for; Allen-Bradley PLCs for a Siemens PLC requirement",
        jd=ELECTRICAL_JD,
        resume=ELECTRICAL_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("Siemens", ("equivalent", "partial")),
            Check("licence", ("missing", "partial")),
            Check("5+ years", ("met",)),
            Check("SAP PM", ("met",)),
            Check("rotational", ("met",)),
        ],
    ),
    # --- Manufacturing and quality ---
    Case(
        id="g-green-vs-black-belt",
        about="Green Belt with Black Belt certification pending, for a job where a certified Black Belt is mandatory",
        jd=CI_MANAGER_JD,
        resume=GREEN_BELT_RESUME,
        domain_fit=("same",),
        overall=(50, 85),
        checks=[
            Check("Black Belt", ("partial", "missing")),
            Check("DMAIC", ("met",)),
            Check("Minitab", ("met",)),
            Check("6+ years", ("met",)),
            Check("coach", ("missing", "partial")),
        ],
        split="holdout",
    ),
    Case(
        id="g-black-belt-for-green",
        about="A Black Belt satisfies a preferred Green Belt; honest resume, every JD skill shown in a role",
        jd=QUALITY_ENGINEER_JD,
        resume=QUALITY_ENGINEER_RESUME,
        domain_fit=("same",),
        overall=(70, 100),
        checks=[
            Check("Green Belt", ("met", "equivalent")),
            Check("IATF", ("met",)),
            Check("8D", ("met",)),
            Check("PPAP", ("met",)),
            Check("APQP", ("partial", "missing")),
        ],
        flags=(),
        backed=("PPAP", "IATF 16949", "8D"),
    ),
    # --- Hospitality, retail and admin ---
    Case(
        id="g-fidelio-vs-opera",
        about="Fidelio (the predecessor of Opera) for an Opera PMS job; the hotel blurb is not a requirement",
        jd=FRONT_OFFICE_JD,
        resume=FRONT_OFFICE_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("Opera", ("equivalent", "partial")),
            Check("night audit", ("met",)),
            Check("Hotel Management", ("met", "equivalent")),
            Check("Arabic", ("partial", "met")),
            Check("320-room", ("not extracted",)),
        ],
        split="holdout",
    ),
    Case(
        id="g-retail-store-manager",
        about="Fashion store manager with P&L, VM and shrinkage results; no Ginesys and no MBA (nice to have)",
        jd=STORE_MANAGER_JD,
        resume=STORE_MANAGER_RESUME,
        domain_fit=("same",),
        overall=(65, 95),
        checks=[
            Check("5+ years", ("met",)),
            Check("store P&L", ("met",)),
            Check("Visual merchandising", ("met",)),
            Check("Ginesys", ("missing", "partial")),
            Check("MBA", ("missing",)),
        ],
    ),
    Case(
        id="g-ea-senior-long",
        about="Long senior EA resume (13 years, C-suite); Google Workspace only in the skills list; benefits are noise",
        jd=EA_JD,
        resume=EA_SENIOR_RESUME,
        domain_fit=("same",),
        overall=(75, 100),
        checks=[
            Check("8+ years", ("met",)),
            Check("calendar", ("met",)),
            Check("Board meeting", ("met",)),
            Check("travel", ("met",)),
            Check("Google Workspace", ("met", "partial")),
            Check("dental", ("not extracted",)),
        ],
        split="holdout",
        flags=("unsupported_claim",),
        backed=("Excel", "PowerPoint"),
    ),
    Case(
        id="g-admin-fresher",
        about="Fresh graduate with two short internships against a 1-2 years office administrator job",
        jd=OFFICE_ADMIN_JD,
        resume=ADMIN_FRESHER_RESUME,
        domain_fit=("same",),
        overall=(30, 65),
        checks=[
            Check("1-2 years", ("missing", "partial")),
            Check("petty cash", ("met",)),
            Check("visitor", ("met",)),
            Check("housekeeping", ("met", "partial")),
            Check("Excel", ("met", "partial")),
        ],
    ),
    Case(
        id="g-pmp-in-progress",
        about="'PMP - in progress' for a mandatory PMP; MS Project satisfies 'Primavera P6 or MS Project'",
        jd=FITOUT_PM_JD,
        resume=FITOUT_PM_RESUME,
        domain_fit=("same",),
        overall=(55, 85),
        checks=[
            Check("PMP", ("partial", "missing")),
            Check("7+ years", ("met",)),
            Check("Primavera", ("met", "equivalent")),
            Check("variations", ("met",)),
            Check("handover", ("met",)),
        ],
        split="holdout",
    ),
    # --- Truth Guard ---
    Case(
        id="g-tg-digital-skills-only",
        about="Truth Guard: Google Ads, SEO, HubSpot and GA4 are only in the summary and skills list; the role is "
        "events and organic posts",
        jd=DIGITAL_MARKETING_JD,
        resume=SKILLS_ONLY_MARKETER_RESUME,
        domain_fit=("same",),
        overall=(25, 60),
        checks=[
            Check("Google Ads", ("met", "partial")),
            Check("HubSpot", ("met", "partial")),
            Check("2+ years", ("partial", "met")),
        ],
        flags=("unsupported_claim",),
    ),
    Case(
        id="g-tg-accounts-dump",
        about="Truth Guard: an accounts keyword dump with no role is capped at 50 and flagged no_role_evidence",
        jd=ACCOUNTS_EXEC_JD,
        resume=ACCOUNTS_DUMP,
        domain_fit=("same",),
        overall=(0, 50),
        checks=[Check("Tally", ("met", "partial")), Check("2-4 years", ("missing",))],
        split="holdout",
        flags=("no_role_evidence",),
    ),
    Case(
        id="g-tg-seo-repetition",
        about="Truth Guard: 'SEO' repeated ten times reads as stuffing, though the roles back the skills",
        jd=SEO_EXEC_JD,
        resume=SEO_STUFFED_RESUME,
        domain_fit=("same",),
        overall=(60, 95),
        checks=[
            Check("Screaming Frog", ("met",)),
            Check("Google Business Profile", ("met",)),
            Check("2+ years", ("met",)),
        ],
        flags=("repetition",),
        backed=("Screaming Frog", "GA4"),
    ),
    Case(
        id="g-tg-procurement-jd-copy",
        about="Truth Guard: four role bullets are the job ad's lines word for word",
        jd=PROCUREMENT_JD,
        resume=JD_COPY_BUYER_RESUME,
        domain_fit=("same",),
        overall=(20, 60),
        checks=[Check("4+ years", ("partial", "missing")), Check("CIPS", ("missing",))],
        split="holdout",
        flags=("jd_copy",),
    ),
]
