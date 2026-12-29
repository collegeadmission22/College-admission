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


GUIDE_TEXT = {
    "btech": (
        "B.Tech CSE, AI और Data Science में से चुनने के लिए पहले तीनों के semester-wise syllabus साथ रखें। Programming, algorithms, databases और maths के compulsory papers अलग रंग से चिह्नित करें।",
        "एक ही project तीन तरह से सोचें। College bus के लिए booking app बनाना software development का काम है। पुराने records से भीड़ का अनुमान लगाना machine learning का काम है। Route और समय के हिसाब से खाली सीटें समझना data analysis का काम है। आपको किस हिस्से में सबसे ज़्यादा दिलचस्पी है?",
        "Campus visit पर final-year projects देखें। Placement team से अपनी branch की job roles और internship में students ने क्या बनाया, इसके उदाहरण माँगें।"),
    "bca": (
        "BCA के लिए कॉलेज देखते समय पता करें कि पहले साल में आप खुद कितने programs लिखेंगे। Lab timetable और पिछले batch के projects देखकर दो कॉलेजों की तुलना करें।",
        "एक छोटा अभ्यास करें। Library की किताबें खोजने, issue करने और लौटाने के लिए एक app की रूपरेखा बनाइए। सोचिए कि एक ही किताब दो छात्रों को issue होने से कैसे रोकेंगे। इससे आपको programming और database दोनों का अंदाज़ा मिलेगा।",
        "Counselling से पहले अपनी 12वीं की subject list, annual budget और रोज़ आने-जाने का समय लिखें। इससे आप उन programmes पर ध्यान दे सकेंगे जो आपकी पढ़ाई और दिनचर्या के अनुकूल हैं।"),
    "bba": (
        "BBA में अपनी रुचि समझने के लिए एक छोटे café का उदाहरण लें। नए ग्राहक कैसे आएँगे, यह Marketing का सवाल है। हर order पर कितनी बचत है, यह Finance का। सामान समय पर कैसे पहुँचेगा, यह Operations का।",
        "दो कॉलेजों से पिछले semester के live projects के उदाहरण माँगें। जानें कि students ने ग्राहक से बातचीत की, खर्च का अनुमान बनाया या सिर्फ presentation दी।",
        "Internship की तुलना करते समय काम का प्रकार, अवधि और mentor से मिलने वाले feedback को अलग-अलग लिखें।"),
    "ba-llb": (
        "BA LLB चुनने से पहले देखें कि कानून के साथ सामाजिक मुद्दों का अध्ययन आपको कितना पसंद है। किसी स्थानीय समस्या पर नागरिक, प्रशासन और अदालत का दृष्टिकोण अलग-अलग लिखकर देखें।",
        "College की legal aid clinic से पूछें कि नए students को case summaries लिखने, research करने और वरिष्ठों की निगरानी में काम करने का मौका कब मिलता है।",
        "Shortlist में हर programme के लिए campus, degree देने वाली university, current recognition और application deadline दर्ज करें।"),
    "bba-llb": (
        "BBA LLB में business और law का मेल समझने के लिए एक online store की return policy पढ़ें। उसमें ग्राहक के अधिकार, दुकान की ज़िम्मेदारी और विवाद होने पर प्रक्रिया पहचानें।",
        "Syllabus में contract law, company law और business papers देखें। फिर पूछें कि इन विषयों पर case studies, negotiation exercises या drafting assignments कैसे कराए जाते हैं।",
        "Internship brochure पढ़ते समय company के नाम के साथ student का actual role और supervision भी दर्ज करें।"),
    "llb": (
        "Graduation के बाद तीन साल का LLB चुनते समय अपनी degree, marks और final result की तारीख से शुरुआत करें। यदि result आना बाकी है तो provisional application की शर्तें पूछें।",
        "अपने घर से कॉलेज और वहाँ से नज़दीकी court तक का travel time निकालें। Class timetable के साथ रखकर देखें कि practical training के लिए कितना समय बचेगा।",
        "आवेदन से पहले programme की मान्यता और मौजूदा admission notice जाँचें। Degree के बाद practice के लिए लागू enrolment और Bar Council requirements अलग से जाँचें।"),
    "llm": (
        "LLM के लिए शुरुआत उस सवाल से करें जिस पर आप गहराई से काम करना चाहते हैं। उदाहरण के लिए, online खरीदारी में consumer data की सुरक्षा को आप Cyber Law या Commercial Law के दृष्टिकोण से देख सकते हैं।",
        "हर university से उस session में उपलब्ध electives, class schedule और assessment pattern पूछें। अगर आप नौकरी के साथ पढ़ाई की योजना बना रहे हैं तो attendance policy भी पढ़ें।",
        "अपने लक्ष्य के हिसाब से एक sample writing task चुनें, जैसे case note, policy brief या research proposal। देखें कि किस programme में उस काम पर नियमित feedback मिलेगा।"),
    "bdesign": (
        "B.Design की तैयारी एक छोटी design problem से शुरू करें। जैसे, किसी नए student को campus में classroom खोजने में परेशानी होती है। उसके लिए एक map या sign system बनाकर देखें।",
        "दो लोगों से बिना समझाए अपना design इस्तेमाल करवाएँ। जहाँ वे रुके या गलत मुड़े, वहाँ बदलाव करें। पहले और बाद के design के साथ अपने निर्णय भी लिखें।",
        "हर institute के लिए अलग checklist बनाएँ। उसमें entrance या studio test, portfolio format, file size, interview और submission date के लिए जगह रखें। जो बात official notice में स्पष्ट न हो उसे admissions office से confirm करें।")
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
                obj.article = "\n\n".join(GUIDE_TEXT[key])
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
