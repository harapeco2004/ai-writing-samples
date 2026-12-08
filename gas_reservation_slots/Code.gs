/**
 * Googleカレンダー連携部分（GAS）
 * slotFinder.js の findSlots / formatSlot を同じプロジェクトに入れて使う。
 *
 * シート「設定」の想定：
 *   A列: グループ名（スタッフ / 支度部屋 / スタジオ）
 *   B列: 名前
 *   C列: カレンダーID
 * シート「条件」の想定：
 *   B1: 開始日  B2: 終了日  B3: 所要時間（分）  B4: 営業開始(09:00)  B5: 営業終了(18:00)
 *   B6: 必要スタッフ数  B7: 必要支度部屋数  B8: 必要スタジオ数
 * 結果はシート「候補」に書き出す。
 */

function onOpen() {
  SpreadsheetApp.getUi().createMenu("予約候補")
    .addItem("候補日を出す", "listCandidates")
    .addToUi();
}

function listCandidates() {
  const ss = SpreadsheetApp.getActive();
  const cond = ss.getSheetByName("条件").getRange("B1:B8").getDisplayValues().map(function (r) { return r[0]; });
  const from = new Date(cond[0]);
  const to = new Date(cond[1]);
  to.setHours(23, 59, 59);

  // 日付の一覧
  const dates = [];
  for (let d = new Date(from); d <= to; d.setDate(d.getDate() + 1)) {
    dates.push(Utilities.formatDate(d, "Asia/Tokyo", "yyyy-MM-dd"));
  }

  // カレンダーから予定を取得
  const resources = {};
  const rows = ss.getSheetByName("設定").getDataRange().getValues().slice(1);
  rows.forEach(function (r) {
    const group = r[0], name = r[1], calId = r[2];
    if (!group || !calId) return;
    const cal = CalendarApp.getCalendarById(calId);
    if (!cal) throw new Error("カレンダーが見つかりません: " + name);
    resources[group] = resources[group] || {};
    resources[group][name] = cal.getEvents(from, to)
      .filter(function (ev) { return ev.getMyStatus() !== CalendarApp.GuestStatus.NO; })
      .map(function (ev) { return { start: ev.getStartTime(), end: ev.getEndTime() }; });
  });

  const slots = findSlots({
    dates: dates,
    dayStart: cond[3],
    dayEnd: cond[4],
    durationMin: Number(cond[2]),
    stepMin: 30,
    resources: resources,
    need: { "スタッフ": Number(cond[5]), "支度部屋": Number(cond[6]), "スタジオ": Number(cond[7]) }
  });

  const out = ss.getSheetByName("候補") || ss.insertSheet("候補");
  out.clear();
  out.appendRow(["候補", "開始", "終了"]);
  slots.forEach(function (s) { out.appendRow([formatSlot(s), s.start, s.end]); });
  SpreadsheetApp.getActive().toast(slots.length + "件の候補が見つかりました");
}
