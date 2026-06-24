DROP DATABASE IF EXISTS versus;
CREATE DATABASE versus;
USE versus;

-- 1. Users Table
CREATE TABLE Users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(20) NOT NULL UNIQUE,
    email VARCHAR(30) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL,
    optional_bio TEXT,
    date DATE NOT NULL
);

-- 2. Brackets Table (Includes the missing CHECK constraints from part 1)
CREATE TABLE Brackets (
    bracket_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(20) NOT NULL,
    description TEXT,
    create_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL,
    entrant_count INT NOT NULL,
    optional_prediction_deadline DATETIME,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    CONSTRAINT chk_bracket_status CHECK (status IN ('draft', 'predictions_open', 'round_1', 'round_2', 'round_3', 'round_4', 'round_5', 'completed')),
    CONSTRAINT chk_entrant_count CHECK (entrant_count IN (4, 8, 16, 32))
);

-- 3. Entrants Table
CREATE TABLE Entrants (
    entrant_id INT AUTO_INCREMENT PRIMARY KEY,
    bracket_id INT NOT NULL,
    entrant_name VARCHAR(20) NOT NULL,
    seed_num INT NOT NULL,
    optional_image_URL VARCHAR(150),
    UNIQUE (bracket_id, seed_num),
    FOREIGN KEY (bracket_id) REFERENCES Brackets(bracket_id) ON DELETE CASCADE
);

-- 4. Matchups Table
CREATE TABLE Matchups (
    matchup_id INT AUTO_INCREMENT PRIMARY KEY,
    bracket_id INT NOT NULL,
    round_num INT NOT NULL,
    slot_num INT NOT NULL,
    vote_counters INT NOT NULL DEFAULT 0,
    entrantA_id INT NULL, 
    entrantB_id INT NULL, 
    winner_id INT NULL, 
    UNIQUE (bracket_id, round_num, slot_num),
    FOREIGN KEY (bracket_id) REFERENCES Brackets(bracket_id) ON DELETE CASCADE,
    FOREIGN KEY (entrantA_id) REFERENCES Entrants(entrant_id) ON DELETE SET NULL,
    FOREIGN KEY (entrantB_id) REFERENCES Entrants(entrant_id) ON DELETE SET NULL,
    FOREIGN KEY (winner_id) REFERENCES Entrants(entrant_id) ON DELETE SET NULL
);

-- 5. Predictions Table
CREATE TABLE Predictions (
    prediction_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    matchup_id INT NOT NULL,
    entrant_id INT NOT NULL,
    points INT NOT NULL DEFAULT 0,
    is_correct BOOLEAN DEFAULT NULL,
    sub_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (matchup_id) REFERENCES Matchups(matchup_id) ON DELETE CASCADE,
    FOREIGN KEY (entrant_id) REFERENCES Entrants(entrant_id) ON DELETE CASCADE,
    CONSTRAINT unique_user_prediction_per_matchup UNIQUE (user_id, matchup_id)
);

-- 6. Votes Table
CREATE TABLE Votes (
    vote_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    matchup_id INT NOT NULL,
    entrant_id INT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (matchup_id) REFERENCES Matchups(matchup_id) ON DELETE CASCADE,
    FOREIGN KEY (entrant_id) REFERENCES Entrants(entrant_id) ON DELETE CASCADE,
    CONSTRAINT unique_user_vote_per_matchup UNIQUE (user_id, matchup_id)
);

-- 7. Comments Table
CREATE TABLE Comments (
    comment_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    matchup_id INT NOT NULL,
    text TEXT NOT NULL,
    create_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (matchup_id) REFERENCES Matchups(matchup_id) ON DELETE CASCADE
);

-- 8. Follows Table (Includes the missing self-follow constraint from part 1)
CREATE TABLE Follows (
    follower_id INT NOT NULL,
    followed_id INT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (follower_id, followed_id),
    FOREIGN KEY (follower_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (followed_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    CONSTRAINT chk_no_self_follow CHECK (follower_id <> followed_id)
);

-- 9. Achievements Catalog Table
CREATE TABLE Achievements (
    code VARCHAR(50) PRIMARY KEY, 
    name VARCHAR(100) NOT NULL,
    description TEXT NOT NULL
);

-- 10. User Achievements Bridge Table
CREATE TABLE user_achie (
    user_id INT NOT NULL,
    code VARCHAR(50) NOT NULL,
    `when` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, code),
    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (code) REFERENCES Achievements(code) ON DELETE CASCADE
);

-- Seed baseline achievements so triggers work later
INSERT INTO Achievements (code, name, description) VALUES 
('bracket_maker', 'Tournament Host', 'Hosted your first bracket structure on the platform.'),
('locked_in', 'Master Predictor', 'Successfully logged your 10th tournament match prediction.');