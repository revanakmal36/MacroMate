from datetime import date, timedelta


def calorie_progress(c, user, day):
    start = day - timedelta(days=29)
    rows = c.all("""SELECT m.logged_date, SUM(m.total_calories) AS kcal,
                    (SELECT t.target_calories FROM daily_targets t
                     WHERE t.user_id=m.user_id AND t.effective_date<=m.logged_date
                     ORDER BY t.revision DESC LIMIT 1) AS goal
                    FROM meal_logs m WHERE m.user_id=? AND m.status='confirmed'
                    AND m.logged_date BETWEEN ? AND ? GROUP BY m.user_id,m.logged_date""",
                 (user, str(start), str(day)))
    hits = {date.fromisoformat(str(row["logged_date"])) for row in rows
            if row["goal"] and 95 * row["goal"] <= 100 * row["kcal"] <= 105 * row["goal"]}
    cursor = day if day in hits else day - timedelta(days=1)
    streak = 0
    while cursor in hits:
        streak += 1
        cursor -= timedelta(days=1)
    return dict(hit=day in hits, streak=streak, hits=len(hits))
