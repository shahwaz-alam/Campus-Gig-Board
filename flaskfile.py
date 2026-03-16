from flask import Flask, render_template, request, redirect, url_for, flash, session
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-in-production'

# ── In-memory data store (replace with SQLAlchemy DB in production) ──────────

users        = {}   # { email: { user fields } }
gigs         = []   # list of gig dicts
applications = []   # list of application dicts

# ── Valid statuses ────────────────────────────────────────────────────────────
STATUS_ORDER  = ['open', 'applied', 'in_progress', 'completed']
STATUS_LABELS = {
    'open':        'OPEN',
    'applied':     'APPLIED',
    'in_progress': 'IN PROGRESS',
    'completed':   'DONE',
}
STATUS_EMOJI = {
    'open':        '🟢',
    'applied':     '🔵',
    'in_progress': '🟡',
    'completed':   '✅',
}

# ── Seed gigs ─────────────────────────────────────────────────────────────────
gigs = [
    {
        'id': 1, 'title': 'Design a Hackathon Poster',
        'description': 'Need a vibrant A3 poster for our college hackathon. Must deliver editable file.',
        'category': 'Design', 'bounty': 300, 'deadline': 'Mar 18',
        'poster': 'demo@college.edu', 'status': 'open',
        'applicant': None, 'applications': [],
    },
    {
        'id': 2, 'title': 'Debug My React App',
        'description': 'Small e-commerce project, 2 broken pages. Need fix + explanation in 1 day.',
        'category': 'Code', 'bounty': 500, 'deadline': 'Mar 17',
        'poster': 'demo@college.edu', 'status': 'in_progress',
        'applicant': None, 'applications': [],
    },
    {
        'id': 3, 'title': 'Write a 500-word Blog Post',
        'description': 'Topic: "AI in Education". SEO-friendly, plagiarism-free, informal tone.',
        'category': 'Writing', 'bounty': 200, 'deadline': 'Mar 19',
        'poster': 'demo@college.edu', 'status': 'completed',
        'applicant': None, 'applications': [],
    },
    {
        'id': 4, 'title': 'Create PPT Template',
        'description': '10-slide modern presentation template for student club annual meet.',
        'category': 'Design', 'bounty': 250, 'deadline': 'Mar 20',
        'poster': 'demo@college.edu', 'status': 'open',
        'applicant': None, 'applications': [],
    },
]

next_id = 5

# ── Helpers ───────────────────────────────────────────────────────────────────

def current_user():
    email = session.get('user')
    if email and email in users:
        return users[email]
    return None

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user():
            flash('Please log in first.')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def get_gig(gig_id):
    return next((g for g in gigs if g['id'] == gig_id), None)

def user_application(gig_id, email):
    return next((a for a in applications if a['gig_id'] == gig_id and a['applicant'] == email), None)

# ── Routes ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return redirect(url_for('dashboard') if current_user() else url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = users.get(email)
        if not user or user['password'] != password:
            flash('Invalid email or password.')
            return redirect(url_for('login'))
        session['user'] = email
        flash('🎉 Welcome back, ' + user['username'] + '!')
        return redirect(url_for('dashboard'))
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email            = request.form.get('email', '').strip().lower()
        username         = request.form.get('username', '').strip()
        password         = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        skills_str       = request.form.get('skills', '')

        if password != confirm_password:
            flash('Passwords do not match.')
            return redirect(url_for('register'))
        if len(password) < 6:
            flash('Password must be at least 6 characters.')
            return redirect(url_for('register'))
        if email in users:
            flash('An account with this email already exists.')
            return redirect(url_for('register'))

        users[email] = {
            'email': email, 'username': username, 'password': password,
            'skills': [s.strip() for s in skills_str.split(',') if s.strip()],
            'skills_str': skills_str, 'bio': '',
            'earned': 0, 'posted': 0, 'applied': 0, 'completed': 0,
        }
        session['user'] = email
        flash('🎉 Account created! Welcome, ' + username + '!')
        return redirect(url_for('dashboard'))
    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    user = current_user()
    annotated = []
    for g in gigs:
        app_obj = user_application(g['id'], user['email'])
        annotated.append({
            **g,
            'user_applied':    app_obj is not None,
            'user_app_status': app_obj['status'] if app_obj else None,
            'is_poster':       g['poster'] == user['email'],
            'applicant_count': len([a for a in applications if a['gig_id'] == g['id']]),
        })
    stats = {
        'posted':    sum(1 for g in gigs if g['status'] == 'open'),
        'completed': sum(1 for g in gigs if g['status'] == 'completed'),
        'paid':      f"{sum(g['bounty'] for g in gigs if g['status'] == 'completed'):,}",
    }
    return render_template('dashboard.html',
        gigs=annotated, current_user=user, stats=stats,
        STATUS_LABELS=STATUS_LABELS, STATUS_EMOJI=STATUS_EMOJI,
    )


@app.route('/post-gig', methods=['POST'])
@login_required
def post_gig():
    global next_id
    user = current_user()
    title       = request.form.get('title', '').strip()
    description = request.form.get('description', '').strip()
    category    = request.form.get('category', 'Other')
    bounty      = request.form.get('bounty', 0)
    deadline    = request.form.get('deadline', '')

    if not title or not description or not bounty or not deadline:
        flash('⚠️ Please fill in all fields.')
        return redirect(url_for('dashboard'))
    try:
        dl_fmt = datetime.strptime(deadline, '%Y-%m-%d').strftime('%b %d')
    except ValueError:
        dl_fmt = deadline

    gigs.insert(0, {
        'id': next_id, 'title': title, 'description': description,
        'category': category, 'bounty': int(bounty), 'deadline': dl_fmt,
        'poster': user['email'], 'status': 'open',
        'applicant': None, 'applications': [],
    })
    next_id += 1
    user['posted'] = user.get('posted', 0) + 1
    flash('📌 Gig posted successfully!')
    return redirect(url_for('dashboard'))


@app.route('/gig/<int:gig_id>')
@login_required
def gig_detail(gig_id):
    user     = current_user()
    gig      = get_gig(gig_id)
    if not gig:
        flash('Gig not found.')
        return redirect(url_for('dashboard'))
    gig_apps = [a for a in applications if a['gig_id'] == gig_id]
    app_obj  = user_application(gig_id, user['email'])
    is_poster = gig['poster'] == user['email']
    return render_template('gig_detail.html',
        gig=gig, current_user=user,
        gig_apps=gig_apps, app_obj=app_obj, is_poster=is_poster,
        STATUS_LABELS=STATUS_LABELS, STATUS_EMOJI=STATUS_EMOJI,
        STATUS_ORDER=STATUS_ORDER,
    )


@app.route('/apply/<int:gig_id>', methods=['GET', 'POST'])
@login_required
def apply(gig_id):
    user = current_user()
    gig  = get_gig(gig_id)
    if not gig:
        flash('Gig not found.')
        return redirect(url_for('dashboard'))
    if gig['poster'] == user['email']:
        flash('⚠️ You cannot apply to your own gig.')
        return redirect(url_for('gig_detail', gig_id=gig_id))
    if user_application(gig_id, user['email']):
        flash('You have already applied to this gig.')
        return redirect(url_for('gig_detail', gig_id=gig_id))

    if request.method == 'POST':
        applications.append({
            'id':        len(applications) + 1,
            'gig_id':    gig_id,
            'applicant': user['email'],
            'username':  user['username'],
            'pitch':     request.form.get('pitch', '').strip(),
            'portfolio': request.form.get('portfolio', '').strip(),
            'timeline':  request.form.get('timeline', '').strip(),
            'status':    'applied',
            'applied_at': datetime.now().strftime('%b %d, %H:%M'),
        })
        if gig['status'] == 'open':
            gig['status'] = 'applied'
        user['applied'] = user.get('applied', 0) + 1
        return render_template('success.html',
            current_user=user, emoji='🚀', title="Application Sent!",
            message="Your application has been submitted. The gig poster will review it and reach out to you soon.",
            detail={
                'Gig': gig['title'], 'Bounty': f"₹{gig['bounty']}",
                'Deadline': gig['deadline'], 'Status': '🔵 Applied',
            }
        )
    return render_template('apply.html', gig=gig, current_user=user)


@app.route('/gig/<int:gig_id>/update-status', methods=['POST'])
@login_required
def update_gig_status(gig_id):
    user = current_user()
    gig  = get_gig(gig_id)
    if not gig or gig['poster'] != user['email']:
        flash('⚠️ Not authorised.')
        return redirect(url_for('dashboard'))
    new_status = request.form.get('status', '').strip()
    if new_status not in STATUS_ORDER:
        flash('⚠️ Invalid status.')
        return redirect(url_for('gig_detail', gig_id=gig_id))
    old_status = gig['status']
    gig['status'] = new_status
    if new_status == 'completed' and old_status != 'completed':
        accepted = next((a for a in applications if a['gig_id'] == gig_id and a['status'] == 'accepted'), None)
        if accepted:
            worker = users.get(accepted['applicant'])
            if worker:
                worker['earned']    = worker.get('earned', 0) + gig['bounty']
                worker['completed'] = worker.get('completed', 0) + 1
    flash(f"✅ Status updated to {STATUS_LABELS[new_status]}!")
    return redirect(url_for('gig_detail', gig_id=gig_id))


@app.route('/gig/<int:gig_id>/accept/<int:app_id>', methods=['POST'])
@login_required
def accept_applicant(gig_id, app_id):
    user = current_user()
    gig  = get_gig(gig_id)
    if not gig or gig['poster'] != user['email']:
        flash('⚠️ Not authorised.')
        return redirect(url_for('dashboard'))
    for a in applications:
        if a['gig_id'] == gig_id:
            a['status'] = 'accepted' if a['id'] == app_id else 'rejected'
    gig['status'] = 'in_progress'
    flash('🎉 Applicant accepted! Gig is now In Progress.')
    return redirect(url_for('gig_detail', gig_id=gig_id))


@app.route('/about')
def about():
    return render_template('about.html', current_user=current_user())


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = current_user()
    if request.method == 'POST':
        user['username']   = request.form.get('username', user['username']).strip()
        user['bio']        = request.form.get('bio', '').strip()
        skills_str         = request.form.get('skills', '')
        user['skills_str'] = skills_str
        user['skills']     = [s.strip() for s in skills_str.split(',') if s.strip()]
        flash('💾 Profile updated!')
        return redirect(url_for('profile'))
    my_gigs    = [g for g in gigs if g['poster'] == user['email']]
    my_apps    = [a for a in applications if a['applicant'] == user['email']]
    user_stats = {
        'posted':    user.get('posted', 0),
        'applied':   user.get('applied', 0),
        'completed': user.get('completed', 0),
        'earned':    user.get('earned', 0),
    }
    return render_template('profile.html',
        current_user=user, user_stats=user_stats,
        my_gigs=my_gigs, my_apps=my_apps,
        STATUS_LABELS=STATUS_LABELS, STATUS_EMOJI=STATUS_EMOJI,
    )


if __name__ == '__main__':
    app.run(debug=True)