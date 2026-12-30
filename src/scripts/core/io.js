/* ==========================================================================
   导入 / 导出 / 清空
   ========================================================================== */

(function (TW) {
  'use strict';

  function fileStamp() {
    var d = new Date();
    return d.getFullYear() + '-' +
      String(d.getMonth() + 1).padStart(2, '0') + '-' +
      String(d.getDate()).padStart(2, '0');
  }

  function exportData() {
    var blob = new Blob([JSON.stringify(TW.store.snapshot(), null, 2)],
      { type: 'application/json' });
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = '毕业论文工作台进度_' + fileStamp() + '.json';
    a.click();
    URL.revokeObjectURL(a.href);
    TW.dom.toast('已导出');
  }

  /** 解析导入内容，成功返回 true。供 UI 与测试共用。 */
  function applyImport(text) {
    var d;
    try { d = JSON.parse(text); } catch (e) { return false; }
    if (!d || typeof d !== 'object') return false;
    TW.store.replace(d);
    return true;
  }

  function importData(input) {
    var f = input.files && input.files[0];
    if (!f) return;
    var r = new FileReader();
    r.onload = function () {
      var ok = applyImport(String(r.result));
      if (ok) { TW.app.refresh(); TW.dom.toast('导入成功'); }
      else { TW.dom.toast('文件格式错误'); }
    };
    r.readAsText(f);
    input.value = '';
  }

  function resetAll() {
    if (!confirm('确定清空全部勾选、指标和备忘？此操作不可撤销。')) return;
    TW.store.reset();
    TW.app.refresh();
    TW.dom.toast('已清空');
  }

  TW.io = {
    exportData: exportData,
    applyImport: applyImport,
    importData: importData,
    resetAll: resetAll
  };
})(globalThis.TW || (globalThis.TW = {}));
