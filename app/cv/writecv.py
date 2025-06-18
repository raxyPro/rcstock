import xml.etree.ElementTree as ET

def parse_cv(xml_file):
    tree = ET.parse(xml_file)
    root = tree.getroot()
    cv = {}
    cv['name'] = root.findtext('name')
    cv['tag'] = root.findtext('tag')
    cv['profile'] = root.findtext('profile')
    cv['phone'] = root.findtext('phone')
    cv['email'] = root.find('email').text if root.find('email') is not None else ''
    cv['title'] = root.findtext('title')
    cv['summary'] = root.findtext('summary')
    cv['summary1'] = root.findtext('summary1')
    cv['exp'] = []
    expall = root.findall('exp')
    #print(type(exp))
    #print(exp.text)
    if expall is not None:
        print("Found experience section")        
        for exp in expall:
            print(exp)
            exp_data = {}
            exp_data['org'] = exp.findtext('org')
            exp_data['role'] = exp.findtext('role')
            exp_data['title'] = exp.findtext('title')
            exp_data['clients'] = []
            for client in exp.findall('client'):
                client_data = {}
                client_data['org'] = client.findtext('org')
                client_data['keyResp'] = client.findtext('keyResp')
                client_data['keyResults'] = client.findtext('keyResults')
                exp_data['clients'].append(client_data)
            cv['exp'].append(exp_data)
    print(f"Parsed {len(cv['exp'])} experience entries")
    cv['education'] = []
    education = root.find('education')
    if education is not None:
        for edu in education:
            cv['education'].append(edu.text)

    cv['allcerts'] = []
    allcerts = root.find('allcerts')
    if allcerts is not None:
        for cert in allcerts:
            cv['allcerts'].append(cert.text)
    print(cv['allcerts'])
    return cv

def render_html(cv):
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{cv['name']} - CV</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
        body {{ background: #f8f9fa; }}
        .cv-header {{ background: #343a40; color: #fff; padding: 2rem; border-radius: 0.5rem; }}
        .cv-section {{ margin-top: 2rem; }}
        .cv-title {{ font-size: 1.5rem; font-weight: bold; }}
        .cv-subtitle {{ font-size: 1.1rem; color: #6c757d; }}
        .cv-list li {{ margin-bottom: 0.5rem; }}
    </style>
</head>
<body>
<div class="container my-5">
    <div class="cv-header text-center">
        <h1>{cv['name']}</h1>
        <div class="cv-subtitle">{cv['title']}</div>
        <div>{cv['tag']}</div>
        <div>
            <a href="{cv['profile']}" class="text-light">{cv['profile']}</a>
        </div>
        <div>{cv['phone']} | {cv['email']}</div>
    </div>
    <div class="cv-section">
        <h2 class="cv-title">Summary</h2>
        <p>{cv['summary']}</p>
        <ul class="cv-list">
            {''.join(f'<li>{line.strip()}</li>' for line in (cv['summary1'] or '').split('•') if line.strip())}
        </ul>
    </div>
    <div class="cv-section">
        <h2 class="cv-title">Experience</h2>
        {"".join(render_org(org) for org in cv['exp'])}
    </div>
    <div class="cv-section">
        <h2 class="cv-title">Education</h2>
        <ul>
            {''.join(f'<li>{edu}</li>' for edu in cv['education'])}
        </ul>
    </div>
    <div class="cv-section">
        <h2 class="cv-title">Certifications</h2>
        <ul>
            {''.join(f'<li>{cert}</li>' for cert in cv['allcerts'])}
        </ul>
    </div>
</div>
</body>
</html>
"""
    return html

def render_org(org):
    html = '<div class="mb-4">'
    if org.get('org'):
        html += f'<h5>{org["org"]}</h5>'
    if org.get('title'):
        html += f'<div><strong>{org["title"]}</strong></div>'
    if org.get('role'):
        html += f'<div>{org["role"]}</div>'
    if org.get('clients'):
        for client in org['clients']:
            html += f'<div><strong>Client:</strong> {client["org"]}</div>'
            if client.get('keyResp'):
                html += f'<div><em>Responsibilities:</em> {client["keyResp"]}</div>'
            if org.get('keyResult'):
                html += f'<div><strong>Key Results:</strong> {org["keyResult"]}</div>'
    html += '</div>'
    return html

if __name__ == "__main__":
    xml_file = "ramcv.xml"
    cv = parse_cv(xml_file)
    print(f"Parsed CV: {cv['name']}")
    html = render_html(cv)
    with open("cv.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("CV has been rendered to cv.html")