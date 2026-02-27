from flask import render_template, Blueprint

vuln_bp = Blueprint('vuln', __name__, url_prefix='/vuln')

@vuln_bp.route('/<vuln_id>')
def vuln_page(vuln_id):
    templates = {
        'a01': 'vulns/a01.html',
        'a02': 'vulns/a02.html',
        'a03': 'vulns/a03.html',
        'a04': 'vulns/a04.html',
        'a05': 'vulns/a05.html',
        'a06': 'vulns/a06.html',
        'a07': 'vulns/a07.html',
        'a08': 'vulns/a08.html',
        'a09': 'vulns/a09.html',
        'a10': 'vulns/a10.html',
        'xss': 'vulns/xss.html',
    }
    tpl = templates.get(vuln_id)
    if not tpl:
        return "Not found", 404
    return render_template(tpl)