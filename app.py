import streamlit as st
import re
from datetime import datetime
from difflib import SequenceMatcher

# 設定網頁標題與手機版優化
st.set_page_config(page_title="LINE 簽到自動比對系統", layout="centered")
st.title("📱 LINE 簽到自動比對系統")

# ================= 固定的配置設定 =================
TARGET_PEOPLE = {
    "李美玲": ["00:00", "00:30"],  
    "吳柏憲": ["04:00", "04:30"],  
    "呂健瑋": ["05:15", "05:45"],
    "柯嫦嬅": ["06:00", "06:30"],   
    "林群凱": ["06:00", "06:30"],  
    "帥韻佳": ["06:30", "07:00"],  
    "夏道緣": ["07:00", "07:30"],   
    "劉倢伶": ["07:00", "07:30"],
    "劉冠宏": ["07:30", "08:00"],   
    "陳佩穎": ["07:30", "08:00"],
    "沙文瑤": ["08:00", "08:30"],   
    "黃振興": ["10:00", "10:30"],   
    "胡春生": ["21:45", "22:15"],   
    "邱耀逸": ["22:00", "22:30"]
}

ALIAS_CONFIG = {
    "林群凱": "Calvin Lin",  
    "帥韻佳": "帥韻佳"
}
# =======================================================

def get_similarity(str1, str2):
    return SequenceMatcher(None, str1, str2).ratio()

def clean_only_chinese(text):
    chinese_chars = re.findall(r'[\u4e00-\u9fff]+', text)
    return "".join(chinese_chars)

def standardize_date(date_text):
    clean_date = re.sub(r'[\.-]', '/', date_text.strip())
    return clean_date[:10]

def is_name_matched(target_name, raw_chat_name):
    if target_name in ALIAS_CONFIG:
        alias_keyword = ALIAS_CONFIG[target_name]
        if alias_keyword.lower() in raw_chat_name.lower():
            return True
    cleaned_chat_name = clean_only_chinese(raw_chat_name)
    if cleaned_chat_name:
        if len(cleaned_chat_name) >= 2 and (cleaned_chat_name in target_name or target_name in cleaned_chat_name):
            return True
        if get_similarity(target_name, cleaned_chat_name) >= 0.5:
            return True
    return False

# --- 網頁前端介面設計 ---
st.markdown("### 1. 請選擇或輸入查詢日期")
input_date = st.date_input("查詢日期", datetime.today())
TARGET_DATE = input_date.strftime("%Y/%m/%d")

st.markdown("### 2. 請貼上 LINE 群組簽到紀錄")
chat_content = st.text_area("在此貼上複製的文字...", height=250, placeholder="例如：\n2026.02.09 星期一\n19:00 高紫綾 紫綾上...")

# 按鈕觸發比對
if st.button("🚀 開始智慧比對", type="primary"):
    if not chat_content.strip():
        st.error("⚠️ 請先貼上 LINE 紀錄文字！")
    else:
        normalized_target_date = standardize_date(TARGET_DATE)
        current_date_str = "" 
        extracted_messages = []
        seen_outputs = set()
        successful_arrivals = set()
        
        # 直接讀取文字方塊中的每一行
        lines = chat_content.split("\n")

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 1. 偵測日期行
            date_match = re.match(r'^(\d{4}[\./-]\d{2}[\./-]\d{2})', line)
            if date_match: 
                current_date_str = standardize_date(date_match.group(1))
                continue

            if current_date_str != normalized_target_date:
                continue

            # 2. 偵測對話行
            if re.match(r'^\d{2}:\d{2}', line):
                # 【智慧防禦優化】避免後面沒有文字導致 split 失敗崩潰
                time_split = line.split(maxsplit=1)
                if len(time_split) < 2:
                    continue # 只有時間，後面沒有名字，這行屬於無效行，直接略過
                    
                time_str, remaining = time_split
                split_parts = remaining.rsplit(maxsplit=1)
                
                if len(split_parts) == 2:
                    chat_name = split_parts[0].strip()
                    action_content = split_parts[1].strip()
                    
                    if "上" in action_content:
                        time_limit_seconds = 600    
                        status_type = "上線"
                    elif "下" in action_content:
                        time_limit_seconds = 1800   
                        status_type = "下線"
                    else:
                        time_limit_seconds = 600    
                        status_type = "一般"
                    
                    for target_name, target_times in TARGET_PEOPLE.items():
                        if is_name_matched(target_name, chat_name):
                            hour, minute = map(int, time_str.split(":"))
                            try:
                                msg_datetime = datetime.strptime(f"{current_date_str} {hour:02d}:{minute:02d}", "%Y/%m/%d %H:%M")
                            except ValueError:
                                continue

                            for target_time_str in target_times:
                                t_hour, t_minute = map(int, target_time_str.split(":"))
                                target_datetime = datetime.strptime(f"{normalized_target_date} {t_hour:02d}:{t_minute:02d}", "%Y/%m/%d %H:%M")
                                
                                time_difference = abs((msg_datetime - target_datetime).total_seconds())
                                
                                if time_difference <= time_limit_seconds:
                                    formatted_msg = f"[{time_str}] [{status_type}成功] {chat_name} -> {action_content} (目標:{target_time_str})"
                                    if formatted_msg not in seen_outputs:
                                        extracted_messages.append(formatted_msg)
                                        seen_outputs.add(formatted_msg)
                                    successful_arrivals.add((target_name, target_time_str))

        # 3. 結算應到未到
        absent_people = []
        for target_name, target_times in TARGET_PEOPLE.items():
            for target_time_str in target_times:
                if (target_name, target_time_str) not in successful_arrivals:
                    absent_people.append(f"❌ [應到未到] {target_name} (預計目標時間: {target_time_str})")

        # --- 網頁畫面結果輸出 ---
        st.success("📊 比對完成！報告產出如下：")
        st.markdown(f"#### 📅 {normalized_target_date} 簽到報表")
        
        col1, col2 = st.columns(2)
        with col1:
            st.metric("正常簽到筆數", len(extracted_messages))
        with col2:
            st.metric("未到人次", len(absent_people))
            
        st.markdown("---")
        st.markdown("#### 🟢 正常簽到人員紀錄")
        if extracted_messages:
            for msg in extracted_messages:
                st.write(msg)
        else:
            st.info("無符合時間內簽到之人員。")

        st.markdown("#### 🔴 應到未到人員名單")
        if absent_people:
            for msg in absent_people:
                st.write(msg)
        else:
            st.balloons() 
            st.success("全體人員皆已在所有指定時間內簽到完畢！")