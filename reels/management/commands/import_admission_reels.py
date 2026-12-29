"""Create unpublished records only. Curated course text doubles as editable starter copy."""
from datetime import date

import re
from django.core.files.storage import default_storage
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from admissions.models import Course
from reels.models import Answer, ChannelPost, Reel

DATA = [
("btech", "B.Tech CSE", "Engineering", "CSE, AI or data science after Class 12?",
 "हर ब्रांच में programming, maths और lab work का हिस्सा देखें। जिस क्षेत्र में जाना चाहते हैं, उसके दो projects के उदाहरण कॉलेज से माँगें।",
 "How should I compare placement packages?", "Compare the same branch and graduating year. Ask for the median package and numbers eligible, participating and placed, not just the largest offer."),
("bca", "BCA", "Computer Applications", "Build a portfolio while studying BCA",
 "एक छोटा ऐप बनाकर शुरू करें। उसमें डेटा कैसे सेव होता है और गलत इनपुट को कैसे संभाला, यह समझाना सीखें। कॉलेज की लैब और internship support की तुलना करें।",
 "Can I apply without Maths?", "Check the university’s current BCA subject list against your Class 12 marksheet. Some programmes require Maths or a listed computer subject."),
("bba", "BBA", "Management", "Which business specialisation suits you?",
 "किसी दुकान की मासिक बिक्री का विश्लेषण करें या उसके लिए छोटा प्रचार अभियान बनाकर देखें। इससे analytics और marketing के काम का फर्क समझ आएगा।",
 "What should I check before choosing a BBA programme?", "Ask when specialisation choices are made, whether all electives run each year, and how internships are assessed."),
("ba-llb", "BA LLB", "Law", "Study law alongside the social sciences",
 "पहले साल के विषय देखें और संविधान, समाज और राजनीति से जुड़े दो electives चुनें। Moot court और legal aid clinic में छात्रों की भूमिका के बारे में पूछें।",
 "How does BA LLB differ from BBA LLB?", "Compare the non-law papers. BA LLB usually includes social sciences, while BBA LLB focuses on business subjects. Check each syllabus."),
("bba-llb", "BBA LLB", "Law", "Business, contracts and legal careers",
 "कंपनी के अनुबंध और विवादों में दिलचस्पी है तो business law के साथ accounting और management papers देखें। किसी क्लिनिक में contract drafting का अभ्यास मिलता है या नहीं, यह पूछें।",
 "Does this degree guarantee corporate law work?", "No. Compare supervised drafting opportunities, internships and recent recruiter roles for this programme."),
("llb", "LLB", "Law", "Three-year LLB after graduation",
 "Graduation की marksheet और 2027 का admission notice साथ रखकर eligibility देखें। कॉलेज का समय, attendance और court visits की लागत भी बजट में जोड़ें।",
 "Is admission possible without an entrance test?", "Check the current selection procedure for the specific university. Do not assume a merit route exists unless the admission notice confirms it."),
("llm", "LLM", "Law", "Choosing a law specialisation after LLB",
 "एक शोध प्रश्न लिखें और देखें कि कौन-से faculty members उस विषय पर काम करते हैं। Dissertation, library access और elective choices की तुलना करें।",
 "Which LLM is best for research?", "Shortlist courses with relevant supervisors, research methods training and a dissertation option. Ask to see recent dissertation topics."),
("bdesign", "B.Design", "Design", "From sketchbook to design portfolio",
 "एक प्रोजेक्ट में शुरुआती विचार, दो अलग drafts और अंतिम डिज़ाइन दिखाएँ। फ़ीस के साथ software, printing और materials का खर्च भी पूछें।",
 "What belongs in a design portfolio?", "Follow the institute’s brief. Show the problem, alternatives you considered, feedback and the finished work. Label your own contribution to group projects.")
]


QUESTIONS = {
    "btech": ("CSE लें या AI? Placement report में कौन से तीन आँकड़े देखें?", "Branch-wise median, eligible students और placed students एक ही batch के देखें।"),
    "bca": ("12वीं में Maths नहीं थी। BCA की eligibility कैसे जाँचें?", "अपनी marksheet के subject names को 2027 की university brochure में दिए subject combinations से मिलाएँ।"),
    "bba": ("BBA में Marketing या Analytics कैसे चुनें?", "एक ही दुकान के लिए पहले campaign लिखें, फिर बिक्री का chart बनाकर देखें। कौन सा काम आपको ज़्यादा पसंद आया?"),
    "ba-llb": ("BA LLB या BBA LLB में क्या फर्क है?", "दोनों के पहले साल के non-law subjects साथ रखकर social sciences और business papers की तुलना करें।"),
    "bba-llb": ("Corporate Law में रुचि है। Campus visit पर क्या पूछें?", "पूछें कि students को contracts draft करने और lawyer से feedback लेने का मौका कब मिलता है।"),
    "llb": ("Graduation के बाद बिना entrance के LLB मिल सकता है?", "हर university का selection process अलग हो सकता है। Merit route तभी मानें जब official notice में साफ़ लिखा हो।"),
    "llm": ("LLM के लिए सही specialisation कैसे चुनें?", "एक research question चुनें और उस पर काम करने वाले faculty और हाल के dissertation topics की सूची देखें।"),
    "bdesign": ("B.Design portfolio में सिर्फ final artwork रखें?", "Institute की portfolio guidelines देखें। अनुमति हो तो sketch, feedback और revised design भी दिखाएँ।"),
}


class Command(BaseCommand):
    help = "Import eight reviewed media paths as drafts. Existing records are never overwritten."

    def add_arguments(self, parser):
        parser.add_argument("--guides-only", action="store_true")
        parser.add_argument("--upload-date", type=date.fromisoformat, required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        for pos, (key, name, category, hook, tip, question, answer) in enumerate(DATA):
            slug = key + "-2027"
            if Reel.objects.filter(slug=slug).exists():
                continue
            base = "admission_reels/" + slug
            for ext in ([] if options["guides_only"] else [".jpg", ".mp4"]):
                if not default_storage.exists(base + ext):
                    raise CommandError("Missing media: " + base + ext)
            title = f"{name} Admission 2027 | Delhi-NCR"
            desc = f"{hook} Compare eligibility, fees and practical learning before shortlisting colleges."
            article = tip + "\n\nFor your shortlist, check the official 2027 admission notice, total fees and deadlines directly with the institution. Admission and placement are not guaranteed."
            obj = Reel(title=title, slug=slug, description=desc, article=article, category=category,
                       display_order=pos, video_file=base+".mp4", poster_file=base+".jpg",
                       upload_date=options['upload_date'], duration_seconds=58 if key=="bba" else 30,
                       square=key!="bba", featured=True)
            if options["guides_only"]:
                obj.video_file = obj.poster_file = ""
                obj.guide_only = True
                obj.article = QUESTIONS[key][0] + "\n\n" + QUESTIONS[key][1] + "\n\n" + tip + "\n\n" + (
                    "Shortlist two colleges. Use the latest official fee schedules to compare tuition, compulsory charges, travel and accommodation. Confirm scholarship renewal conditions and refund deadlines in writing.\n\n"
                    "Check the institution’s 2027 notice for subjects, accepted entrance tests and application dates. Admission and placement are not guaranteed.")
            obj.full_clean()
            obj.save()
            normal = lambda s: re.sub("[^a-z0-9]", "", s.lower())
            matches = [c for c in Course.objects.only("id","name") if normal(c.name)==normal(name)]
            if len(matches)==1:
                obj.courses.add(matches[0])
            else:
                self.stdout.write("Review course link: " + slug)
            Answer.objects.create(reel=obj, question=question, answer=answer)
            Answer.objects.create(reel=obj, question=f"How do I shortlist {name} colleges in Delhi-NCR?",
                                  answer=tip + " Share your preferred city and budget during free counselling.")
            local_q, local_a = QUESTIONS[key]
            Answer.objects.create(reel=obj, question=local_q, answer=local_a)
            tag = "#" + normal(name).upper() + "Admission2027"
            posts = {
                "google":f"{title}\n\n{tip}\n\n{question}\n{answer}\n\nUse Learn More for free counselling. {tag} #DelhiNCR",
                "youtube":f"{title} — {hook}\n\n{tip}\n\nExplore options with College Admission. {tag}",
                "facebook":f"{local_q}\n\n{local_a}\n\n{name} Admission 2027 • Delhi-NCR\nFree counselling on WhatsApp: 9911442142. {tag}",
                "instagram":f"{local_q}\n{local_a}\n{name} 2027 • Save this checklist. {tag} #DelhiNCR #CollegeAdmission",
                "linkedin":f"{question}\n\n{answer}\n\nWhat would you check on a {name} campus visit?",
                "blogger":f"{title} | Shortlist checklist\n\n{local_q}\n{local_a}\n\n{article}\n\n{question}\n{answer}\n\nWatch the course video and compare your annual budget on College Admission.",
            }
            for channel, caption in posts.items():
                if options["guides_only"]:
                    caption=caption.replace("Watch the course video and compare", "Compare")
                ChannelPost.objects.create(reel=obj,channel=channel,caption=caption)
            self.stdout.write("Draft: " + slug)
