/* ========================================
   lotto 预测系统 · 交互逻辑
   ======================================== */

const GAME = document.body.dataset.game || '';

// 路径基础：根据页面位置调整
const BASE = location.pathname.includes('/pages/') ? '../' : '';

/** 加载 JSON */
async function loadJSON(url) {
  const resp = await fetch(BASE + url);
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  return resp.json();
}

/** 渲染号码球 */
function renderBalls(nums, cls) {
  return nums.map(n => `<span class="ball ${cls}">${String(n).padStart(2,'0')}</span>`).join('');
}

/** 渲染一行预测 */
function renderRow(main, sub, extra = '') {
  const game = GAME || 'ssq';
  const mainCls = game === 'dlt' ? 'ball-orange' : 'ball-red';
  const subCls = game === 'dlt' ? 'ball-green' : 'ball-blue';
  const html = renderBalls(main, mainCls) + ' + ' + renderBalls(sub, subCls);
  return `<div class="numbers-row flex">${html} <span class="meta">${extra}</span></div>`;
}

/** 渲染状态卡片 */
function renderStatusCard(game, data) {
  const names = { ssq: '双色球', dlt: '大乐透' };
  const stages = data.stage ? data.stage : '—';
  return `<div class="status-card ${game}">
    <div class="label">${names[game]}</div>
    <div class="value">${stages}</div>
    <div class="sub">奖池 ¥${data.pool_yi}亿 · ${data.prediction_count}条预测</div>
  </div>`;
}

/** 加载仪表盘 */
async function loadDashboard() {
  try {
    const status = await loadJSON('data/status.json');
    document.getElementById('status-ssq').innerHTML = renderStatusCard('ssq', status.ssq);
    document.getElementById('status-dlt').innerHTML = renderStatusCard('dlt', status.dlt);
    document.getElementById('updated-at').textContent = '更新: ' + (status.updated_at || '—');
  } catch (e) {
    console.error('仪表盘加载失败:', e);
  }
}

/** 加载详情页（分页支持） */
let _detailData = null;
let _detailPage = 0;
let _detailMode = 'operator'; // operator | coverage_single

async function loadDetail(game) {
  try {
    const data = await loadJSON(`data/${game}_latest.json`);
    _detailData = data;
    _detailPage = 0;

    // 标题
    document.getElementById('draw-title').textContent =
      `${game === 'ssq' ? '双色球' : '大乐透'} ${data.draw_num} 期`;
    document.getElementById('stage-badge').textContent = data.stage || '—';
    document.getElementById('session-info').textContent =
      `Session: ${data.session_id} ${data.is_official ? '✅正式' : '🔬测试'}`;

    // 运营方OPI
    const opList = document.getElementById('operator-list');
    if (data.operator && data.operator.length) {
      opList.innerHTML = data.operator.map(p =>
        renderRow(p.main, p.sub, `OPI ${p.opi}`)
      ).join('');
    } else {
      opList.innerHTML = '<div class="text-muted">暂无数据</div>';
    }

    // 覆盖单注
    const cs = data.coverage_single;
    if (cs && cs.bets && cs.bets.length) {
      document.getElementById('coverage-info').textContent =
        `${cs.bets.length}注 · ¥${cs.total_cost}`;
      _detailMode = 'coverage_single';
      renderCoveragePage(0);
    } else {
      document.getElementById('coverage-info').textContent = '暂无数据';
      document.getElementById('coverage-list').innerHTML = '<div class="text-muted">暂无数据</div>';
    }

    // 复式推荐
    const cc = data.coverage_compound;
    if (cc) {
      const f = game === 'ssq' ? 'reds' : 'front';
      const s = game === 'ssq' ? 'blues' : 'back';
      document.getElementById('compound-strategy').textContent = cc.strategy || '—';
      document.getElementById('compound-tickets').textContent = `${cc.ticket_count}注`;
      document.getElementById('compound-cost').textContent = `¥${cc.total_cost}`;
      document.getElementById('compound-numbers').innerHTML =
        renderRow(cc.main || [], cc.sub || []);
    }

  } catch (e) {
    console.error('详情页加载失败:', e);
  }
}

function renderCoveragePage(page) {
  const cs = _detailData?.coverage_single;
  if (!cs || !cs.bets || !cs.bets.length) return;
  const total = cs.bets.length;
  if (page >= total) page = total - 1;
  if (page < 0) page = 0;
  _detailPage = page;

  const bet = cs.bets[page];
  document.getElementById('coverage-list').innerHTML = renderRow(bet.main, bet.sub);
  document.getElementById('page-info').textContent = `第 ${page+1}/${total} 注`;
  document.getElementById('btn-prev').onclick = () => renderCoveragePage(page - 1);
  document.getElementById('btn-next').onclick = () => renderCoveragePage(page + 1);
  document.getElementById('btn-prev').disabled = page <= 0;
  document.getElementById('btn-next').disabled = page >= total - 1;
}

/** 加载对比页 */
async function loadCompare() {
  try {
    const history = await loadJSON('data/history.json');
    const tbody = document.querySelector('#history-table tbody');
    if (!history.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="text-center text-muted">暂无对比记录</td></tr>';
      return;
    }
    tbody.innerHTML = history.map(r => {
      const tag = r.is_official
        ? '<span class="tag tag-official">正式</span>'
        : '<span class="tag tag-test">测试</span>';
      const gameName = r.game === 'ssq' ? '双色球' : '大乐透';
      return `<tr>
        <td>${gameName}</td><td>${r.draw_num}</td>
        <td>${r.prediction_type}</td><td>${tag}</td>
        <td>${r.best_prize || '—'}</td>
        <td>¥${(r.total_prize || 0).toFixed(0)}</td>
      </tr>`;
    }).join('');
  } catch (e) {
    console.error('对比页加载失败:', e);
  }
}
