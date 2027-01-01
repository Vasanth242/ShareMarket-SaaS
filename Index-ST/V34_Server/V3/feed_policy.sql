CREATE INDEX IF NOT EXISTS notice_universe ON universe(day,side);
-- Only routine spot status chatter is muted. sent=2 means intentionally suppressed.
CREATE TABLE IF NOT EXISTS feed_notice(
 day TEXT,name TEXT,token INTEGER,started INTEGER,last_tick INTEGER,
 notified INTEGER DEFAULT 0,last_warn INTEGER DEFAULT 0,healthy_since INTEGER,
 active INTEGER DEFAULT 0,PRIMARY KEY(day,name));
DROP TRIGGER IF EXISTS quiet_spot_status;
CREATE TRIGGER quiet_spot_status AFTER INSERT ON outbox
WHEN NEW.sent=0 AND (NEW.body='PAPER • All three spot feeds fresh'
 OR (NEW.body LIKE 'PAPER • Missing recent ticks: %' AND instr(NEW.body,' | ')=0)
 OR NEW.body LIKE 'PAPER - Missing fresh ticks %'
 OR NEW.body LIKE 'PAPER - Fresh ticks received for all three indices - %')
BEGIN
 UPDATE outbox SET sent=2 WHERE seq=NEW.seq;
END;
DROP TRIGGER IF EXISTS monitor_spot_status;
CREATE TRIGGER monitor_spot_status AFTER INSERT ON paper_state
WHEN NEW.day=date('now','+330 minutes') AND time('now','+330 minutes') BETWEEN '09:15:00' AND '15:29:59'
BEGIN
 INSERT INTO feed_notice(day,name,token,started)
 SELECT NEW.day,u.name,u.token,CAST(strftime('%s','now') AS INTEGER)
 FROM universe u WHERE u.day=NEW.day AND u.side='SPOT'
 AND NOT EXISTS(SELECT 1 FROM feed_notice f WHERE f.day=NEW.day AND f.name=u.name);
 UPDATE feed_notice SET
 last_tick=coalesce((SELECT CAST(strftime('%s',t) AS INTEGER) FROM ticks
 WHERE ticks.day=NEW.day AND ticks.token=feed_notice.token ORDER BY seq DESC LIMIT 1),started),
 active=coalesce(json_extract(NEW.state,'$."'||name||'-M11".left'),0)>0
 WHERE day=NEW.day;
 UPDATE feed_notice SET healthy_since=CASE WHEN strftime('%s','now')-last_tick<=5
 THEN coalesce(healthy_since,CAST(strftime('%s','now') AS INTEGER)) ELSE NULL END
 WHERE day=NEW.day;
 INSERT INTO outbox(body)
 SELECT 'PAPER • '||name||' spot feed restored | '||time('now','+330 minutes')||' IST'
 FROM feed_notice WHERE day=NEW.day AND notified>0 AND strftime('%s','now')-healthy_since>=30;
 UPDATE feed_notice SET notified=0 WHERE day=NEW.day AND notified>0 AND strftime('%s','now')-healthy_since>=30;
 UPDATE feed_notice SET notified=CASE WHEN active THEN 2 ELSE 1 END,last_warn=CAST(strftime('%s','now') AS INTEGER)
 WHERE day=NEW.day AND ((active AND notified<2 AND strftime('%s','now')-last_tick>3)
 OR (notified=0 AND strftime('%s','now')-last_tick>=180 AND strftime('%s','now')-last_warn>=1800));
END;
DROP TRIGGER IF EXISTS send_spot_warning;
CREATE TRIGGER send_spot_warning AFTER UPDATE OF last_warn ON feed_notice
WHEN NEW.last_warn!=OLD.last_warn OR NEW.notified!=OLD.notified
BEGIN
 INSERT INTO outbox(body) VALUES('PAPER • '||NEW.name||CASE WHEN NEW.active THEN ' spot stale • open paper trade'
 ELSE ' spot stale for 3+ min' END||' | '||time('now','+330 minutes')||' IST');
END;