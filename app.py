import streamlit as st
import sqlite3
import pandas as pd
from datetime import date

# --- 1. DATENBANK SETUP ---
def get_db_connection():
    conn = sqlite3.connect('familienplaner.db')
    return conn

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS dienstplan (
            datum TEXT PRIMARY KEY,
            papa_arbeitet BOOLEAN,
            mama_arbeitet BOOLEAN,
            betreuungszeit TEXT,
            uebernachtung BOOLEAN,
            oma_zusage TEXT
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# --- 2. LOGIN SYSTEM ---
st.sidebar.title("🔐 Login")
benutzer = st.sidebar.selectbox(
    "Wer bist du?", 
    ["Bitte wählen...", "Papa", "Mama", "Oma Bettina", "Oma Jutta"]
)

st.title("👨‍👩‍👧 Familien-Dienstplaner")

# --- 3. LOGIK FÜR ELTERN (Eingabe) ---
if benutzer in ["Papa", "Mama"]:
    st.header(f"Hallo {benutzer}! Trag hier deine Schichten ein:")
    
    ausgewaehltes_datum = st.date_input("Tag auswählen", date.today())
    
    col1, col2 = st.columns(2)
    with col1:
        papa_check = st.checkbox("Papa arbeitet")
    with col2:
        mama_check = st.checkbox("Mama arbeitet")
        
    st.write("---")
    st.subheader("Betreuungsdetails (falls benötigt)")
    
    betreuungszeit = st.text_input("Genaue Uhrzeit (z.B. 14:00 - 18:00 Uhr)")
    uebernachtung = st.checkbox("Übernachtung nötig? 🌙")
        
    if st.button("Dienst speichern"):
        conn = get_db_connection()
        c = conn.cursor()
        
        c.execute("SELECT oma_zusage FROM dienstplan WHERE datum=?", (str(ausgewaehltes_datum),))
        result = c.fetchone()
        oma_zusage = result[0] if result else "Offen"
        
        c.execute('''
            INSERT OR REPLACE INTO dienstplan 
            (datum, papa_arbeitet, mama_arbeitet, betreuungszeit, uebernachtung, oma_zusage)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (str(ausgewaehltes_datum), papa_check, mama_check, betreuungszeit, uebernachtung, oma_zusage))
        
        conn.commit()
        conn.close()
        st.success(f"Dienst für den {ausgewaehltes_datum} gespeichert!")

# --- 4. LOGIK FÜR OMAS (Betreuung übernehmen) ---
elif benutzer in ["Oma Bettina", "Oma Jutta"]:
    st.header(f"Hallo {benutzer}! Hier wird Hilfe gebraucht:")
    
    conn = get_db_connection()
    # HIER IST DIE ÄNDERUNG: Wir laden erst alle Daten und filtern dann sicher in Python
    df_alle = pd.read_sql_query("SELECT * FROM dienstplan", conn)
    conn.close()
    
    if not df_alle.empty:
        # Sichere Prüfung, ob beide arbeiten (egal ob als 1 oder True gespeichert)
        hilfe_wird_gebraucht = False
        
        for index, row in df_alle.iterrows():
            if row['papa_arbeitet'] in [1, True, "1"] and row['mama_arbeitet'] in [1, True, "1"]:
                hilfe_wird_gebraucht = True
                
                zeit_text = row['betreuungszeit'] if row['betreuungszeit'] else "Keine genaue Zeit angegeben"
                nacht_text = "Ja 🌙" if row['uebernachtung'] in [1, True, "1"] else "Nein"
                
                st.info(f"""
                📅 **Datum:** {row['datum']}
                ⏰ **Zeitraum:** {zeit_text}
                🛏️ **Übernachtung:** {nacht_text}
                📊 **Status:** {row['oma_zusage']}
                """)
                
                if row['oma_zusage'] == "Offen":
                    if st.button(f"Ich übernehme am {row['datum']}", key=row['datum']):
                        conn = get_db_connection()
                        c = conn.cursor()
                        c.execute("UPDATE dienstplan SET oma_zusage=? WHERE datum=?", (benutzer, row['datum']))
                        conn.commit()
                        conn.close()
                        st.rerun()
                        
        if not hilfe_wird_gebraucht:
            st.success("Aktuell gibt es keine Überschneidungen. Entspannt euch! ☕")
    else:
        st.success("Aktuell gibt es keine Überschneidungen. Entspannt euch! ☕")

else:
    st.info("Bitte wähle links in der Seitenleiste deinen Namen aus, um dich einzuloggen.")

# --- 5. GEMEINSAME KALENDERANSICHT ---
st.divider()
st.header("📅 Gesamt-Übersicht")

conn = get_db_connection()
df_kalender = pd.read_sql_query("SELECT * FROM dienstplan ORDER BY datum ASC", conn)
conn.close()

if not df_kalender.empty:
    # Sichere Umwandlung für die Kalenderanzeige
    df_kalender['papa_arbeitet'] = df_kalender['papa_arbeitet'].isin([1, True, "1"]).map({True: 'Ja', False: 'Nein'})
    df_kalender['mama_arbeitet'] = df_kalender['mama_arbeitet'].isin([1, True, "1"]).map({True: 'Ja', False: 'Nein'})
    df_kalender['uebernachtung'] = df_kalender['uebernachtung'].isin([1, True, "1"]).map({True: 'Ja 🌙', False: '-'})
    
    def status_ermitteln(row):
        if row['papa_arbeitet'] == 'Ja' and row['mama_arbeitet'] == 'Ja':
            if row['oma_zusage'] == 'Offen':
                return "🆘 Hilfe benötigt!"
            else:
                return f"✅ {row['oma_zusage']}"
        return "🆗 Eltern"

    df_kalender['Status'] = df_kalender.apply(status_ermitteln, axis=1)
    
    df_kalender = df_kalender[['datum', 'papa_arbeitet', 'mama_arbeitet', 'betreuungszeit', 'uebernachtung', 'Status']]
    df_kalender.columns = ['Datum', 'Papa', 'Mama', 'Uhrzeit', 'Übernachtung', 'Betreuung']
    
    st.dataframe(df_kalender, use_container_width=True, hide_index=True)
else:
    st.write("Der Kalender ist noch leer.")