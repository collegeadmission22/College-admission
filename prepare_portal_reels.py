"""Validate December portal anchors without writing files. --stage only accepts a separate staging checkout."""
import argparse
import ast
from pathlib import Path


def once(text, anchor, replacement):
    if text.count(anchor)!=1:
        raise ValueError("Missing or ambiguous integration point: " + anchor[:55])
    return text.replace(anchor,replacement,1)


def detail_changes(read):
    """Follow literal detail includes. Change only the standard templates and full-page roots."""
    import re
    changes = {}
    for kind, standard in (("course","course_detail_before_cse7_final.html"),
                           ("college","college_detail_standard.html")):
        pending=[kind+"_detail.html"]
        seen=set()
        while pending:
            name=pending.pop()
            if name in seen or "popup" in name or "bridge" in name:
                continue
            seen.add(name)
            path="templates/admissions/"+name
            body=read(path)
            if name==standard:
                anchor="{% include 'admissions/_seo_answers.html' %}"
                strip="{% load admission_reels %}{% reel_strip '"+kind+"' "+kind+" %}"
                changes[path]=once(body,anchor,strip+"\n"+anchor)
                continue
            root='<div id="root"></div>'
            if root not in body:
                pending.extend(re.findall(r"""{%\s*include\s+['"]admissions/([a-zA-Z0-9][\w.-]*\.html)['"]""",body))
                continue
            # Never insert markup inside an embedded bundle, popup or frame.
            if '<iframe' in body or '</body>' not in body or re.search(r'<body\b',body) is None:
                raise ValueError("Review nonstandard document: "+name)
            before=body.split(root)[0]
            marker=list(re.finditer(r"{%\s*(endverbatim|verbatim)\s*%}",before))
            tag="{% load admission_reels %}{% detail_videos '"+kind+"' "+kind+" %}"
            if marker and marker[-1].group(1)=="verbatim":
                tag="{% endverbatim %}"+tag+"{% verbatim %}"
            changes[path]=once(body,root,root+tag)
        if standard not in seen:
            raise ValueError("Standard layout missing: "+standard)
    return changes


def transform(root):
    changes={}
    def read(key):
        path=root/key
        if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
            raise ValueError(key)
        return path.read_text()

    base="templates/base.html"
    nav="templates/admissions/_app_navigation.html"
    home="templates/admissions/home.html"
    seo="{% include 'admissions/_seo_head.html' %}"
    custom="""{% if request.resolver_match.namespace == 'reels' or request.resolver_match.namespace == 'guides' %}<title>{% block title %}College Admission{% endblock %}</title><meta name="description" content="{% block meta_description %}Admission guides and videos for students in Delhi-NCR{% endblock %}">{% block extra_head %}{% endblock %}{% else %}"""+seo+"{% endif %}"
    link="""<a href="{% url 'contact' %}">"""
    links="{% include 'reels/navigation.html' %}"+link
    enquiry="{% include 'admissions/_unified_quick_enquiry.html' %}"
    assets="""{% load static %}<link rel="stylesheet" href="{% static 'reels/reels.css' %}"><script defer src="{% static 'reels/unified.js' %}"></script>"""+enquiry+"""<script defer src="{% static 'reels/reels.js' %}"></script>"""
    s=once(once(once(read(base),seo,custom),link,links),enquiry,assets)
    popup="""{{ portal_settings.auto_open_popup|yesno:'true,false' }}"""
    changes[base]=once(s,popup,"{% if reel %}false{% else %}"+popup+"{% endif %}")
    changes[nav]=once(read(nav),link,links)
    anchor='<section class="hp-soft"><div class="container hp-block" id="colleges">'
    changes[home]=once(read(home),anchor,"{% load admission_reels %}{% reel_strip 'home' %}"+anchor)
    if changes[home].index('id="courses"')>changes[home].index("reel_strip 'home'"):
        raise ValueError("Unexpected course order")
    urls="config/urls.py"
    entry='path("", include("admissions.urls"))'
    changes[urls]=once(read(urls),entry,'path("reels/", include("reels.urls")),\n    path("blog/", include("reels.blog_urls")),\n    '+entry)
    view="admissions/unified_quick_enquiry.py"
    saved="        lead = _save_public_lead(form, 'Website')"
    changes[view]=once(read(view),saved,saved+"\n        from reels.attribution import record_reel\n        record_reel(lead, data)")
    js="static/js/unified-quick-enquiry.js"
    anchor="var data=new FormData(form);"
    changes[js]=once(read(js),anchor,anchor+"""
if(opener && opener.dataset && opener.dataset.reelSlug){
 data.set('reel_slug',opener.dataset.reelSlug);
 data.set('reel_channel',new URLSearchParams(location.search).get('utm_source')||'website');
 data.set('reel_intent',opener.dataset.leadSource||'Website');
}
""")
    inc="templates/admissions/_unified_quick_enquiry.html"
    changes[inc]=once(read(inc),"?v=20261029a","?v=20261229-reels")
    changes.update(detail_changes(read))
    for path,value in changes.items():
        if path.endswith('.py'):
            ast.parse(value)
    return changes


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--stage",action="store_true")
    args=parser.parse_args()
    root=args.root.resolve()
    changes=transform(root)
    print("Validated:",sorted(changes))
    if args.stage:
        if not (root/".reels-staging").is_file() or not (root/"reels/attribution.py").is_file():
            raise SystemExit("Requires staging marker and reels app")
        for path,content in changes.items():
            (root/path).write_text(content)
