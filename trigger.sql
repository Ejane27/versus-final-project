USE versus;

-- =========================================================================
-- TRIGGER 1: PREDICTIONS STATE ENFORCEMENT
-- =========================================================================
DROP TRIGGER IF EXISTS before_prediction_insert;
DELIMITER $$

CREATE TRIGGER before_prediction_insert
BEFORE INSERT ON Predictions
FOR EACH ROW
BEGIN
    DECLARE bracket_state VARCHAR(20);
    
    SELECT status INTO bracket_state
    FROM Brackets b
    JOIN Matchups m ON b.bracket_id = m.bracket_id
    WHERE m.matchup_id = NEW.matchup_id;
    
    IF bracket_state <> 'predictions_open' THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Submission error: Predictions may only be submitted while the bracket is in predictions_open state.';
    END IF;
END$$

DELIMITER ;


-- =========================================================================
-- TRIGGER 2: VOTING ROUND WINDOW VERIFICATION
-- =========================================================================
DROP TRIGGER IF EXISTS before_vote_insert;
DELIMITER $$

CREATE TRIGGER before_vote_insert
BEFORE INSERT ON Votes
FOR EACH ROW
BEGIN
    DECLARE active_bracket_status VARCHAR(20);
    DECLARE targeted_matchup_round INT;
    DECLARE expected_status VARCHAR(20);
    
    SELECT b.status, m.round INTO active_bracket_status, targeted_matchup_round
    FROM Brackets b
    JOIN Matchups m ON b.bracket_id = m.bracket_id
    WHERE m.matchup_id = NEW.matchup_id;
    
    SET expected_status = CONCAT('round_', targeted_matchup_round);
    
    IF active_bracket_status <> expected_status THEN
        SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Submission error: Votes may only be cast on a matchup whose round equals the brackets current round.';
    END IF;
END$$

DELIMITER ;


-- =========================================================================
-- TRIGGER 3: AUTOMATIC 'BRACKET_MAKER' ACHIEVEMENT AWARD
-- =========================================================================
DROP TRIGGER IF EXISTS after_bracket_insert_achievement;
DELIMITER $$

CREATE TRIGGER after_bracket_insert_achievement
AFTER INSERT ON Brackets
FOR EACH ROW
BEGIN
    IF (SELECT COUNT(*) FROM Brackets WHERE host_id = NEW.host_id) = 1 THEN
        INSERT IGNORE INTO user_achie (user_id, code, `when`)
        VALUES (NEW.host_id, 'bracket_maker', NOW());
    END IF;
END$$

DELIMITER ;


-- =========================================================================
-- TRIGGER 4: AUTOMATIC 'LOCKED_IN' ACHIEVEMENT AWARD
-- =========================================================================
DROP TRIGGER IF EXISTS after_prediction_insert_achievement;
DELIMITER $$

CREATE TRIGGER after_prediction_insert_achievement
AFTER INSERT ON Predictions
FOR EACH ROW
BEGIN
    IF (SELECT COUNT(*) FROM Predictions WHERE user_id = NEW.user_id) = 10 THEN
        INSERT IGNORE INTO user_achie (user_id, code, `when`)
        VALUES (NEW.user_id, 'locked_in', NOW());
    END IF;
END$$

DELIMITER ;