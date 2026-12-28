import streamlit as st
import pandas as pd
from database import connection,fetch_data,delete_all_data,fill,clean

conn = connection()
cur = conn.cursor()
df=fetch_data()
def filling():
    global conn,cur,df
    fill(conn,cur,df)
st.sidebar.title("Settings")
if st.sidebar.button("Fill Data"):
    filling()
    cur.execute("select * from price_history")
    row=cur.fetchall()
    df_main=pd.DataFrame(row,columns=["id","product_id","name","price","checked_at"])
    st.write(df_main)
if st.sidebar.button("Delete"):
    delete_all_data(conn,cur)

st.title("Price Monitor")


tab1,tab2,tab3=st.tabs(["Decreased table","increased table","category summary"])
cur.execute("select * from price_history")
row=cur.fetchall()
df_main=pd.DataFrame(row,columns=["id","product_id","name","price","checked_at"])
inc={}
dec={}
for i in range(1,21):
    d=df_main[df_main["product_id"]==i]["price"]
    if (d.iloc[0]-d.iloc[1])<=-0.05: 
        inc[i]=round(((d.iloc[1]-d.iloc[0])/d.iloc[0])*100,2)
    if (d.iloc[0]-d.iloc[1])>=0.05:   
        dec[i]=round(((d.iloc[1]-d.iloc[0])/d.iloc[0])*100,2)
rows=[]
for i,x in dec.items():
    rows.append({
    'product_id':i,
    'title':df_main.loc[i-1,"name"],
    "old_price":df_main[df_main["product_id"]==i].iloc[0]["price"],
    "new_price":df_main[df_main["product_id"]==i].iloc[1]["price"],
    "prcnt(drop)":x})
df_table1 = pd.DataFrame(rows,columns=['product_id', 'title', 'old_price','new_price','prcnt(drop)'])

with tab1:
    st.dataframe(df_table1[df_table1["prcnt(drop)"]<st.sidebar.slider("Decreased %", -8, 0, -2)])
rows2=[]
for i,x in inc.items():
    rows2.append({
    'product_id':i,
    'title':df_main.loc[i-1,"name"],
    "old_price":df_main[df_main["product_id"]==i].iloc[0]["price"],
    "new_price":df_main[df_main["product_id"]==i].iloc[1]["price"],
    "prcnt(up)":x})
df_table2 = pd.DataFrame(rows2,columns=['product_id', 'title', 'old_price','new_price','prcnt(up)'])
with tab2:
    st.dataframe(df_table2[df_table2["prcnt(up)"]>st.sidebar.slider("Increased %", 0, 8, 2)])
with tab3:
    df=df[["id","title","category"]]
    df["prct"]=0
    df["prct"] = df["prct"].astype(float)
    for i in df["id"]:
        if i in inc:
            df.loc[df["id"] == i, "prct"] = float(round(inc[i], 2))
        elif i in dec:
            df.loc[df["id"] == i, "prct"] = float(round(dec[i], 2))
    totals = df.groupby("category")["prct"].sum()
    totals = totals.sort_values()
    st.dataframe(totals)
    totals=totals.reset_index()
    for i in totals[totals["prct"]<0]["category"]:

        st.write(f"it's time to buy {i} because the price has dropped")
    if st.toggle("Press for charts"):
        st.bar_chart(totals, x="category", y="prct")
        c1, c2, c3, c4 = st.columns(4)

        b1 = c1.button("men's clothing")
        b2 = c2.button("women's clothing")
        b3 = c3.button("electronics")
        b4 = c4.button("jewellery")

        if b1:
            st.bar_chart(df[df["category"]=="men's clothing"],x="title",y="prct")
        if b2:
            st.bar_chart(df[df["category"]=="women's clothing"],x="title",y="prct")
        if b3:
            st.bar_chart(df[df["category"]=="electronics"],x="title",y="prct")
        if b4:
            st.bar_chart(df[df["category"]=="jewelery"], x="title", y="prct")
cur.close()
conn.close()
