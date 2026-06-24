######################################
# VERSUS skeleton app.py
# CS460 Final Project
######################################
# Covers the core: register/login, create bracket, browse, view.
# Students extend with: predictions, voting, round-closing (stored
# procedure), triggers, leaderboard (window functions), recursive CTE,
# follows, comments, indexes.
###################################################

import flask
from flask import Flask, request, render_template, redirect, url_for
import mysql.connector
import flask_login
import datetime

app = Flask(__name__)
app.secret_key = 'super secret string'  # Change this!

# These will need to be changed according to your credentials.
DB_USER     = 'root'
DB_PASSWORD = '@Squirrel2005'
DB_NAME     = 'versus'
DB_HOST     = 'localhost'

def get_conn():
	return mysql.connector.connect(
		host=DB_HOST,
		user=DB_USER,
		password=DB_PASSWORD,
		database=DB_NAME,
		autocommit=False,
	)

conn = get_conn()


# begin code used for login
login_manager = flask_login.LoginManager()
login_manager.init_app(app)


def getUserList():
	cursor = conn.cursor()
	cursor.execute("SELECT username from Users")
	rows = cursor.fetchall()
	cursor.close()
	return rows


class User(flask_login.UserMixin):
	pass


@login_manager.user_loader
def user_loader(username):
	users = getUserList()
	if not(username) or username not in str(users):
		return
	user = User()
	user.id = username
	return user


@login_manager.request_loader
def request_loader(request):
	users = getUserList()
	username = request.form.get('username')
	if not(username) or username not in str(users):
		return
	user = User()
	user.id = username
	cursor = conn.cursor()
	cursor.execute("SELECT password FROM Users WHERE username = '{0}'".format(username))
	data = cursor.fetchall()
	cursor.close()
	pwd = str(data[0][0])
	user.is_authenticated = request.form['password'] == pwd
	return user


'''
A new page looks like this:
@app.route('new_page_name')
def new_page_function():
	return new_page_html
'''

@app.route('/login', methods=['GET', 'POST'])
def login():
	if request.method == 'GET':
		return '''
			<form action='login' method='POST'>
				<input type='text' name='username' id='username' placeholder='username' />
				<input type='password' name='password' id='password' placeholder='password' />
				<input type='submit' name='submit' />
			</form><br />
			<a href='/'>Home</a>
		'''
	# The request method is POST (page is receiving data)
	username = request.form['username']
	cursor = conn.cursor()
	# check if username is registered
	cursor.execute("SELECT password FROM Users WHERE username = '{0}'".format(username))
	data = cursor.fetchall()
	cursor.close()
	if data:
		pwd = str(data[0][0])
		if request.form['password'] == pwd:
			user = User()
			user.id = username
			flask_login.login_user(user)
			return redirect(url_for('home'))
	# information did not match
	return "<a href='/login'>Try again</a><br />\
			<a href='/register'>or make an account</a>"


@login_manager.unauthorized_handler
def unauthorized_handler():
	return render_template('unauth.html')


# you can specify specific methods (GET/POST) in the function header instead
# of inside the function body
@app.route("/register", methods=['GET'])
def register():
	return render_template('register.html')


@app.route("/register", methods=['POST'])
def register_user():
	try:
		username = request.form.get('username')
		email    = request.form.get('email')
		password = request.form.get('password')
		bio      = request.form.get('bio')
	except:
		print("couldn't find all tokens")
		return redirect(url_for('register'))
	cursor = conn.cursor()
	if isUsernameUnique(username):
		cursor.execute(
			"INSERT INTO Users (username, email, password, bio) VALUES ('{0}', '{1}', '{2}', '{3}')".format(
				username, email, password, bio or ""))
		conn.commit()
		cursor.close()
		# log user in
		user = User()
		user.id = username
		flask_login.login_user(user)
		return render_template('hello.html', name=username, message='account created')
	else:
		cursor.close()
		print("username already in use")
		return redirect(url_for('register'))


def isUsernameUnique(username):
	# use this to check if a username has already been registered
	cursor = conn.cursor()
	cursor.execute("SELECT username FROM Users WHERE username = '{0}'".format(username))
	rows = cursor.fetchall()
	cursor.close()
	return len(rows) == 0


def getUserIdFromUsername(username):
	cursor = conn.cursor()
	cursor.execute("SELECT user_id FROM Users WHERE username = '{0}'".format(username))
	row = cursor.fetchone()
	cursor.close()
	return row[0] if row else None


def getUsernameFromUserId(uid):
	cursor = conn.cursor()
	cursor.execute("SELECT username FROM Users WHERE user_id = '{0}'".format(uid))
	row = cursor.fetchone()
	cursor.close()
	return row[0] if row else None

# end login code


# begin bracket creation code
@app.route('/create', methods=['GET', 'POST'])
@flask_login.login_required
def create_bracket():
	if request.method == 'POST':
		uid           = getUserIdFromUsername(flask_login.current_user.id)
		title         = request.form.get('title')
		description   = request.form.get('description')
		entrant_count = int(request.form.get('entrant_count'))
		cursor = conn.cursor()

		# 1. insert the bracket row
		cursor.execute(
			"INSERT INTO Brackets (host_id, title, description, entrant_count) VALUES ('{0}', '{1}', '{2}', '{3}')".format(
				uid, title, description or "", entrant_count))
		cursor.execute("SELECT LAST_INSERT_ID()")
		bracket_id = cursor.fetchone()[0]

		# 2. insert all entrants in seed order
		entrant_ids = []
		for seed in range(1, entrant_count + 1):
			entrant_name = request.form.get('entrant_' + str(seed))
			cursor.execute(
				"INSERT INTO Entrants (bracket_id, seed, name) VALUES ('{0}', '{1}', '{2}')".format(
					bracket_id, seed, entrant_name))
			cursor.execute("SELECT LAST_INSERT_ID()")
			entrant_ids.append(cursor.fetchone()[0])

		# 3. create Round 1 matchups (seed pairs: 1v2, 3v4, ...)
		round_1_slots = entrant_count // 2
		for slot in range(1, round_1_slots + 1):
			a = entrant_ids[(slot - 1) * 2]
			b = entrant_ids[(slot - 1) * 2 + 1]
			cursor.execute(
				"INSERT INTO Matchups (bracket_id, round, slot, entrant_a_id, entrant_b_id) VALUES ('{0}', 1, '{1}', '{2}', '{3}')".format(
					bracket_id, slot, a, b))

		# 4. create empty shells for later rounds
		slots = round_1_slots // 2
		round_num = 2
		while slots >= 1:
			for slot in range(1, slots + 1):
				cursor.execute(
					"INSERT INTO Matchups (bracket_id, round, slot) VALUES ('{0}', '{1}', '{2}')".format(
						bracket_id, round_num, slot))
			slots //= 2
			round_num += 1

		conn.commit()
		cursor.close()
		return redirect(url_for('view_bracket', bracket_id=bracket_id))
	else:
		return render_template('create.html')
# end bracket creation code


# begin browse code
def getAllBrackets():
	cursor = conn.cursor()
	cursor.execute(
		"SELECT b.bracket_id, b.title, b.status, b.entrant_count, b.created_at, u.username "
		"FROM Brackets b JOIN Users u ON b.host_id = u.user_id "
		"ORDER BY b.created_at DESC")
	rows = cursor.fetchall()
	cursor.close()
	return rows


@app.route('/browse', methods=['GET'])
def browse():
	brackets = getAllBrackets()
	return render_template('browse.html', brackets=brackets)
# end browse code


# begin bracket view code
def getBracketInfo(bracket_id):
	cursor = conn.cursor()
	cursor.execute(
		"SELECT b.bracket_id, b.title, b.description, b.status, b.entrant_count, u.username "
		"FROM Brackets b JOIN Users u ON b.host_id = u.user_id "
		"WHERE b.bracket_id = '{0}'".format(bracket_id))
	row = cursor.fetchone()
	cursor.close()
	return row


def getMatchupsForBracket(bracket_id):
	cursor = conn.cursor()
	cursor.execute(
		"SELECT m.matchup_id, m.round, m.slot, ea.name, eb.name, ew.name, m.votes_a, m.votes_b "
		"FROM Matchups m "
		"LEFT JOIN Entrants ea ON ea.entrant_id = m.entrant_a_id "
		"LEFT JOIN Entrants eb ON eb.entrant_id = m.entrant_b_id "
		"LEFT JOIN Entrants ew ON ew.entrant_id = m.winner_entrant_id "
		"WHERE m.bracket_id = '{0}' "
		"ORDER BY m.round, m.slot".format(bracket_id))
	rows = cursor.fetchall()
	cursor.close()
	return rows


@app.route('/bracket<bracket_id>', methods=['GET'])
def view_bracket(bracket_id):
	bracket  = getBracketInfo(bracket_id)
	matchups = getMatchupsForBracket(bracket_id)
	
	# 1. Grab the currently logged-in username safely
	current_username = flask_login.current_user.id if flask_login.current_user.is_authenticated else None
	
	# 2. Add name=current_username right here!
	return render_template('bracket.html', bracket=bracket, matchups=matchups, name=current_username)

# default page
@app.route('/', methods=['GET', 'POST'])
def home():
	if request.method == 'POST':
		flask_login.logout_user()
	try:
		username = flask_login.current_user.id
		return render_template('hello.html', name=username, message='welcome to VERSUS')
	except AttributeError:  # not logged in
		return render_template('hello.html', message=None)


# ====================================================================================================
# EXTENSION CAPABILITY 1: RECORDING USER MATCHUP VOTES ATOMICALLY
# ====================================================================================================
# LINE EXPLANATION: Creates a secure POST route that handles live matchup vote clicks.
@app.route('/vote/<int:matchup_id>/<string:team_slot>', methods=['POST'])
@flask_login.login_required
def cast_matchup_vote(matchup_id, team_slot):
    username_string = flask_login.current_user.id
    cursor = conn.cursor()
    try:
        # LINE EXPLANATION: Runs a lookup to translate the cookie's username string into an integer user_id.
        cursor.execute("SELECT user_id FROM Users WHERE username = '{0}'".format(username_string))
        user_row = cursor.fetchone()
        
        if not user_row:
            flask.flash("Voting Error: User not found in database.")
            return redirect(request.referrer or url_for('home'))
            
        user_id = user_row[0]  # Extracts the clean numerical primary key

        # LINE EXPLANATION: Core Transaction Step 1. Inserts a row into the audit log, dynamically 
        # picking the selected entrant_id using an inline subquery CASE statement based on the chosen slot.
        cursor.execute(
            "INSERT INTO Votes (user_id, matchup_id, entrant_id) "
            "VALUES ('{0}', '{1}', (SELECT CASE WHEN '{2}' = 'a' THEN entrant_a_id ELSE entrant_b_id END FROM Matchups WHERE matchup_id = '{1}'))"
            .format(user_id, matchup_id, team_slot)
        )
        
        # LINE EXPLANATION: Core Transaction Step 2. Toggles target string to identify which column counter to increment.
        vote_column = "votes_a" if team_slot == 'a' else "votes_b"
        
        # LINE EXPLANATION: Core Transaction Step 3. Increments the vote counter column directly on the target Matchup row.
        cursor.execute(
            "UPDATE Matchups SET {0} = {0} + 1 WHERE matchup_id = '{1}'"
            .format(vote_column, matchup_id)
        )
        
        # LINE EXPLANATION: **ATOMIC BOUNDARY GATE**: Forces both statements to be permanently written 
        # to the storage engine simultaneously. This fulfills the "all-or-nothing" requirement.
        conn.commit()
        flask.flash("Vote successfully registered!")
    except mysql.connector.Error as err:
        # LINE EXPLANATION: **EMERGENCY ABORT**: If an error occurs (such as a unique constraint failure 
        # where a user tries to double vote), this command rolls back the scratchpad, clearing all changes.
        conn.rollback()
        flask.flash("Voting Error: {0}".format(err.msg))
    finally:
        cursor.close()
    return redirect(request.referrer or url_for('home'))


# ====================================================================================================
# EXTENSION CAPABILITY 2: SAVING USER MATCHUP COMMENTS
# ====================================================================================================
# LINE EXPLANATION: Direct endpoint for textual discussion cards attached underneath matchup slots.
@app.route('/comment/<int:matchup_id>', methods=['POST'])
@flask_login.login_required
def submit_matchup_comment(matchup_id):
    user_id = flask_login.current_user.id
    comment_text = request.form.get('comment_text')
    
    # LINE EXPLANATION: Input validation check to reject completely empty comments or strings full of spaces.
    if not comment_text or comment_text.strip() == "":
        flask.flash("Comment text cannot be empty.")
        return redirect(request.referrer or url_for('home'))
        
    cursor = conn.cursor()
    
    # LINE EXPLANATION: Inserts text into the Comments table. Uses .replace("'", "''") to double escape 
    # apostrophes in Python so literal words (e.g., "Don't") do not trigger syntax parsing breaks in SQL.
    cursor.execute(
        "INSERT INTO Comments (user_id, matchup_id, text) VALUES ('{0}', '{1}', '{2}')"
        .format(user_id, matchup_id, comment_text.replace("'", "''"))
    )
    
    conn.commit()
    cursor.close()
    return redirect(request.referrer or url_for('home'))


# ====================================================================================================
# EXTENSION CAPABILITY 4: USER PROFILE PAGES, STATS, & SOCIAL NETWORKS
# ====================================================================================================
# LINE EXPLANATION: Generates dynamic overview dashboards for user profiles containing social indicators.
@app.route('/profile/<string:username>', methods=['GET'])
def user_profile(username):
    cursor = conn.cursor()
    
    # LINE EXPLANATION: Optimizes lookup overhead by running nested inline scalar subqueries to calculate 
    # total predictions, hosted tournaments, and point tallies inside a single query payload.
    cursor.execute("""
        SELECT user_id, bio, 
            (SELECT COUNT(*) FROM Predictions WHERE user_id = u.user_id) as total_preds,
            (SELECT COUNT(*) FROM Brackets WHERE host_id = u.user_id) as hosted_count,
            (SELECT COALESCE(SUM(points), 0) FROM Predictions WHERE user_id = u.user_id) as total_pts
        FROM Users u 
        WHERE username = %s
    """, (username,))
    
    user_info = cursor.fetchone()
    if not user_info:
        cursor.close()
        return "User Profile Not Found", 404
        
    uid = user_info[0]
    bio = user_info[1] or "No bio provided yet."
    preds_count = user_info[2]
    hosted_count = user_info[3]
    points_sum = user_info[4]
    
    # LINE EXPLANATION: Queries the self-referencing relationship table to collect everyone following this user.
    cursor.execute("""
        SELECT u.username FROM Follows f 
        JOIN Users u ON f.follower_id = u.user_id 
        WHERE f.followed_id = %s
    """, (uid,))
    followers = [r[0] for r in cursor.fetchall()]
    
    # LINE EXPLANATION: Queries the self-referencing relationship table to extract everyone this user is following.
    cursor.execute("""
        SELECT u.username FROM Follows f 
        JOIN Users u ON f.followed_id = u.user_id 
        WHERE f.follower_id = %s
    """, (uid,))
    following = [r[0] for r in cursor.fetchall()]
    
    # LINE EXPLANATION: Conditional look-ahead check. Determines if the logged-in user is already 
    # following this user, allowing the template to toggle between Follow and Following button assets.
    already_following = False
    if flask_login.current_user.is_authenticated:
        my_uid = getUserIdFromUsername(flask_login.current_user.id)
        cursor.execute("""
            SELECT 1 FROM Follows 
            WHERE follower_id = %s AND followed_id = %s
        """, (my_uid, uid))
        already_following = cursor.fetchone() is not None

    cursor.close()
    
    current_user = flask_login.current_user.id if flask_login.current_user.is_authenticated else None
    return render_template(
        'profile.html', 
        p_user=username, 
        p_uid=uid,
        bio=bio, 
        points=points_sum, 
        preds=preds_count, 
        hosted=hosted_count, 
        followers=followers,
        following=following,
        already_following=already_following,
        current_user=current_user
    )

# LINE EXPLANATION: Endpoint to record a new social edge inside the self-referencing table structure.
@app.route('/follow/<int:followed_id>', methods=['POST'])
@flask_login.login_required
def follow_user(followed_id):
    my_uid = getUserIdFromUsername(flask_login.current_user.id)
    
    # LINE EXPLANATION: Critical business constraint enforcement: breaks execution to prevent users from following themselves.
    if my_uid == followed_id:
        flask.flash("Social Error: You cannot follow yourself.")
        return redirect(request.referrer or url_for('home'))
        
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO Follows (follower_id, followed_id) VALUES (%s, %s)",
            (my_uid, followed_id)
        )
        conn.commit()
        flask.flash("Successfully followed user!")
    except mysql.connector.Error as err:
        conn.rollback()
        flask.flash("Error: You are already following this user.")
    finally:
        cursor.close()
        
    return redirect(request.referrer or url_for('home'))


# ====================================================================================================
# EXTENSION CAPABILITY 3: CHAMPION PATH TRAVERSAL (RECURSIVE CTE)
# ====================================================================================================
# LINE EXPLANATION: Leverages an advanced graph-traversal routine to trace a champion's linear history backwards.
@app.route('/bracket/<int:bracket_id>/champion_path', methods=['GET'])
def champion_path(bracket_id):
    cursor = conn.cursor()
    bracket = getBracketInfo(bracket_id)
    if not bracket:
        cursor.close()
        return "Bracket not found", 404

    # LINE EXPLANATION: Initiates the Recursive CTE block.
    # ANCHOR MEMBER: Selects the root tournament matchup row corresponding to the absolute maximum round index.
    # RECURSIVE MEMBER: Iteratively performs an INNER JOIN linking subsequent rows back to preceding round records 
    # (mt.round - 1) where the winner of the past round matches either slot entrant ID of the child node.
    query = """
    WITH RECURSIVE MatchTree AS (
        SELECT m.matchup_id, m.round, m.slot, m.entrant_a_id, m.entrant_b_id, m.winner_entrant_id
        FROM Matchups m
        WHERE m.bracket_id = %s 
          AND m.round = (SELECT MAX(round) FROM Matchups WHERE bracket_id = %s)
        
        UNION ALL
        
        SELECT m_prev.matchup_id, m_prev.round, m_prev.slot, m_prev.entrant_a_id, m_prev.entrant_b_id, m_prev.winner_entrant_id
        FROM Matchups m_prev
        INNER JOIN MatchTree mt ON m_prev.bracket_id = %s
          AND m_prev.round = mt.round - 1
          AND (m_prev.winner_entrant_id = mt.entrant_a_id OR m_prev.winner_entrant_id = mt.entrant_b_id)
    )
    SELECT mt.round, mt.slot, ea.name, eb.name, ew.name
    FROM MatchTree mt
    LEFT JOIN Entrants ea ON mt.entrant_a_id = ea.entrant_id
    LEFT JOIN Entrants eb ON mt.entrant_b_id = eb.entrant_id
    LEFT JOIN Entrants ew ON mt.winner_entrant_id = ew.entrant_id
    ORDER BY mt.round DESC;
    """
    
    try:
        cursor.execute(query, (bracket_id, bracket_id, bracket_id))
        path_rows = cursor.fetchall()
    except mysql.connector.Error as err:
        cursor.close()
        return f"Database Error tracking path: {err.msg}", 500
        
    cursor.close()
    return render_template('champion_path.html', bracket=bracket, path=path_rows)


# ====================================================================================================
# EXTENSION CAPABILITY 5: SUBMIT TOURNAMENT PREDICTIONS GRID
# ====================================================================================================
# LINE EXPLANATION: Handles bulk grid submission sheets containing complete placement expectations.
@app.route('/bracket/<int:bracket_id>/predict', methods=['POST'])
@flask_login.login_required
def save_predictions(bracket_id):
    cursor = conn.cursor()
    my_uid = getUserIdFromUsername(flask_login.current_user.id)
    
    bracket = getBracketInfo(bracket_id)
    if not bracket:
        cursor.close()
        return "Bracket not found", 404
        
    current_status = str(bracket[3]).strip()
    
    # LINE EXPLANATION: Guardrail validation checking against custom trigger parameters. Rejects 
    # submission requests if the tournament state has progressed past acceptable preparation windows.
    if current_status not in ('predictions_open', 'round_1', 'active', 'setup'):
        cursor.close()
        flask.flash(f"Submission error: Predictions are closed. Current status is '{current_status}'.")
        return redirect(url_for('view_bracket', bracket_id=bracket_id))

    try:
        # LINE EXPLANATION: Iterates over the raw form dictionary elements submitted by the user interface.
        for key, value in request.form.items():
            if key.startswith('matchup_predict_') and value:
                matchup_id = key.replace('matchup_predict_', '')
                predicted_winner_name = value
                
                cursor.execute("SELECT entrant_id FROM Entrants WHERE name = %s AND bracket_id = %s", (predicted_winner_name, bracket_id))
                entrant_row = cursor.fetchone()
                
                if entrant_row:
                    predicted_entrant_id = entrant_row[0]
                    
                    # LINE EXPLANATION: Employs an advanced ON DUPLICATE KEY UPDATE overwrite strategy. 
                    # If a user changes their mind before lines lock, this blocks a primary unique key 
                    # violation by seamlessly overwriting the old choice.
                    upsert_query = """
                    INSERT INTO Predictions (user_id, matchup_id, entrant_id)
                    VALUES (%s, %s, %s)
                    ON DUPLICATE KEY UPDATE entrant_id = %s;
                    """
                    cursor.execute(upsert_query, (my_uid, matchup_id, predicted_entrant_id, predicted_entrant_id))
        
        conn.commit()
        flask.flash("Success! Your prediction grid has been locked in successfully.")
    except mysql.connector.Error as err:
        conn.rollback()
        flask.flash(f"Database Error processing predictions: {err.msg}")
    finally:
        cursor.close()
        
    return redirect(url_for('view_bracket', bracket_id=bracket_id))


# ====================================================================================================
# EXTENSION CAPABILITY 6: OPEN VOTING CONTROL
# ====================================================================================================
# LINE EXPLANATION: Shifts tournament state forward to allow the voting process to begin.
@app.route('/bracket/<int:bracket_id>/open_voting', methods=['POST'])
@flask_login.login_required
def open_voting(bracket_id):
    user_name = flask_login.current_user.id
    cursor = conn.cursor()
    try:
        bracket = getBracketInfo(bracket_id)
        if not bracket:
            flask.flash("Bracket not found.")
            return redirect(url_for('home'))
            
        host_name, current_status = bracket[5], str(bracket[3]).strip()
        
        # LINE EXPLANATION: Security guardrail verifying that the user attempting the shift is the actual host.
        if user_name != host_name:
            flask.flash("Unauthorized: Only the host can open voting phases.")
            return redirect(url_for('view_bracket', bracket_id=bracket_id))
            
        if current_status != 'predictions_open':
            flask.flash("Voting is already open or the bracket has progressed!")
            return redirect(url_for('view_bracket', bracket_id=bracket_id))
            
        cursor.execute("UPDATE Brackets SET status = 'round_1' WHERE bracket_id = %s", (bracket_id,))
        conn.commit()
        flask.flash("🚀 Predictions locked! Round 1 voting is now officially OPEN!")
    except mysql.connector.Error as err:
        conn.rollback()
        flask.flash(f"Database error while opening voting: {err.msg}")
    finally:
        cursor.close()
    return redirect(url_for('view_bracket', bracket_id=bracket_id))


# ====================================================================================================
# EXTENSION CAPABILITY 7: CLOSE CURRENT ROUND & ADVANCE (CALLS STORED PROCEDURE)
# ====================================================================================================
# LINE EXPLANATION: Offloads calculation-heavy round processing straight to the database layer.
@app.route('/bracket/<int:bracket_id>/close_round', methods=['POST'])
@flask_login.login_required
def close_bracket_round(bracket_id):
    bracket = getBracketInfo(bracket_id)
    if not bracket:
        return "Bracket not found", 404
        
    if flask_login.current_user.id != bracket[5]:
        flask.flash("Access Denied: Only the bracket host can advance tournament rounds.")
        return redirect(url_for('view_bracket', bracket_id=bracket_id))
        
    cursor = conn.cursor()
    try:
        # LINE EXPLANATION: Leverages .callproc() to trigger the 'close_round' database routine. 
        # This handles vote evaluations, updates prediction point values, and advances winners.
        cursor.callproc('close_round', [bracket_id])
        conn.commit()
        flask.flash("Success! Current round closed. Winners have been advanced!")
    except mysql.connector.Error as err:
        conn.rollback()
        flask.flash(f"Error advancing round: {err.msg}")
    finally:
        cursor.close()
    return redirect(url_for('view_bracket', bracket_id=bracket_id))


# ====================================================================================================
# ADMINISTRATIVE BACKDOOR INTERFACE CONSOLE
# ====================================================================================================
@app.route('/admin', methods=['GET', 'POST'])
@flask_login.login_required
def admin_console():
    if flask_login.current_user.id != 'admin':
        return "Access Denied: Administrative Clearance Required.", 403
        
    result_headers = []
    result_rows = []
    executed_query = ""
    error_message = None

    if request.method == 'POST':
        executed_query = request.form.get('sql_query')
        cursor = conn.cursor()
        try:
            cursor.execute(executed_query)
            if cursor.description:
                result_headers = [desc[0] for desc in cursor.description]
                result_rows = cursor.fetchall()
            conn.commit()
            flask.flash("SQL statement executed successfully.")
        except mysql.connector.Error as err:
            conn.rollback()
            error_message = err.msg
        finally:
            cursor.close()

    return render_template('admin.html', query=executed_query, headers=result_headers, rows=result_rows, error=error_message)


# ====================================================================================================
# EXTENSION CAPABILITY 8: DYNAMIC ANALYTICS LEADERBOARD WITH WINDOW FUNCTIONS
# ====================================================================================================
# LINE EXPLANATION: Employs a complex reporting route that calculates scores and statistical placements.
@app.route('/leaderboard')
def leaderboard():
    # LINE EXPLANATION: Enables dictionary data fetching mapping so returned data maps directly to object keys.
    cursor = conn.cursor(dictionary=True)
    
    # LINE EXPLANATION: Core Analytical Query:
    # 1. COUNT(CASE WHEN...) tracks only correct selections by dropping non-matching rows as NULL values.
    # 2. RANK() assigns placement gaps if identical rows tie for a specific threshold value.
    # 3. DENSE_RANK() calculates position structures sequentially without dropping step increments.
    # 4. PERCENT_RANK() provides percentile placements on a relative mathematical scale from 0.0% to 100.0%.
    query = """
        SELECT 
            u.user_id AS user_id,
            u.username,
            COUNT(CASE WHEN p.is_correct = 1 THEN 1 END) AS correct_picks,
            COUNT(p.user_id) AS total_predictions,
            RANK() OVER (ORDER BY COUNT(CASE WHEN p.is_correct = 1 THEN 1 END) DESC) AS rnk,
            DENSE_RANK() OVER (ORDER BY COUNT(CASE WHEN p.is_correct = 1 THEN 1 END) DESC) AS drnk,
            PERCENT_RANK() OVER (ORDER BY COUNT(CASE WHEN p.is_correct = 1 THEN 1 END) DESC) AS prnk
        FROM Users u
        LEFT JOIN Predictions p ON u.user_id = p.user_id
        GROUP BY u.user_id, u.username
        ORDER BY correct_picks DESC;
    """
    cursor.execute(query)
    leaderboard_data = cursor.fetchall()
    cursor.close()
    return render_template('leaderboard.html', leaderboard=leaderboard_data)


if __name__ == "__main__":
    # Development framework local startup entry point running on port 5001
    app.debug = True
    app.run(port=5001, debug=True)
