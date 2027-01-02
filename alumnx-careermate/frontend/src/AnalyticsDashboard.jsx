import { Activity, CircleDollarSign, MessageSquareText, Users, Cpu, ThumbsUp, MessageCircle, RefreshCw } from "lucide-react";

const numberFormat = new Intl.NumberFormat();

function formatNumber(value) {
  return numberFormat.format(Number(value) || 0);
}

function formatCost(value) {
  return `$${(Number(value) || 0).toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 6,
  })}`;
}

function readableLabel(value) {
  return value
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function StatCard({ icon: Icon, label, value, note, tone }) {
  return (
    <article className="analytics-stat">
      <span className={`analytics-stat-icon ${tone}`}><Icon size={19}/></span>
      <div>
        <span className="analytics-stat-label">{label}</span>
        <strong>{value}</strong>
        <small>{note}</small>
      </div>
    </article>
  );
}

function AnalyticsPanel({ eyebrow, title, icon: Icon, children, className = "" }) {
  return (
    <article className={`analytics-panel ${className}`}>
      <div className="analytics-panel-heading">
        <div>
          <span className="eyebrow">{eyebrow}</span>
          <h3>{title}</h3>
        </div>
        {Icon && <span className="analytics-panel-icon"><Icon size={17}/></span>}
      </div>
      {children}
    </article>
  );
}

export default function AnalyticsDashboard({ analytics, loading, error, onRetry }) {
  if (loading) {
    return <section className="analytics-workspace"><div className="analytics-state">Loading analytics…</div></section>;
  }
  if (error) {
    return (
      <section className="analytics-workspace">
        <div className="analytics-state analytics-state-error">
          <strong>Analytics couldn’t be loaded</strong>
          <span>{error}</span>
          <button className="analytics-retry" onClick={onRetry}><RefreshCw size={14}/> Try again</button>
        </div>
      </section>
    );
  }
  if (!analytics) return null;

  const sentiment = analytics.ai_evaluated_sentiment;
  const sentimentTotal = sentiment.happy + sentiment.neutral + sentiment.unhappy;
  const happyPercent = sentimentTotal ? sentiment.happy / sentimentTotal * 100 : 0;
  const neutralPercent = sentimentTotal ? sentiment.neutral / sentimentTotal * 100 : 0;
  const unhappyPercent = sentimentTotal ? sentiment.unhappy / sentimentTotal * 100 : 0;
  const feedbackItems = analytics.human_feedback.items || [];
  const evaluatedCount = sentimentTotal;
  const maxFeedbackCount = Math.max(feedbackItems.length, evaluatedCount);
  const humanPercent = maxFeedbackCount ? feedbackItems.length / maxFeedbackCount * 100 : 0;
  const aiPercent = maxFeedbackCount ? evaluatedCount / maxFeedbackCount * 100 : 0;
  const aiCoverage = feedbackItems.length
    ? Math.min(evaluatedCount / feedbackItems.length * 100, 100)
    : 0;
  const questions = analytics.most_common_questions || [];
  const maxQuestionCount = Math.max(...questions.map(({ count }) => count), 0);
  const operationTotals = Object.values((analytics.operation_usage || []).reduce((groups, item) => {
    const name = item.operation_name || "other";
    const operation = groups[name] || {
      name,
      input: 0,
      output: 0,
      cost: 0,
      calls: 0,
    };
    operation.input += Number(item.input_tokens) || 0;
    operation.output += Number(item.output_tokens) || 0;
    operation.cost += Number(item.estimated_cost_usd) || 0;
    operation.calls += Number(item.operation_count) || 0;
    groups[name] = operation;
    return groups;
  }, {})).sort((first, second) => second.input + second.output - first.input - first.output);
  const maxOperationTokens = Math.max(
    ...operationTotals.map((operation) => operation.input + operation.output),
    0,
  );
  const recentFeedback = [...feedbackItems]
    .sort((first, second) => new Date(second.created_at).getTime() - new Date(first.created_at).getTime())
    .slice(0, 6);

  return (
    <section className="analytics-workspace analytics-dashboard">
      <div className="analytics-overview">
        <div>
          <span className="eyebrow">WORKSPACE PERFORMANCE</span>
          <h2>Agent analytics</h2>
          <p>Understand activity, feedback, and AI usage at a glance.</p>
        </div>
        <span className="analytics-period"><Activity size={15}/> All time</span>
      </div>

      <div className="analytics-stat-grid">
        <StatCard icon={MessageSquareText} label="Conversations" value={formatNumber(analytics.total_conversations)} note="Total recorded" tone="violet"/>
        <StatCard icon={Users} label="Users" value={formatNumber(analytics.total_users)} note="Registered accounts" tone="blue"/>
        <StatCard icon={Cpu} label="Tokens used" value={formatNumber(analytics.tokens.total)} note="Input + output" tone="green"/>
        <StatCard icon={CircleDollarSign} label="Estimated cost" value={formatCost(analytics.tokens.estimated_cost_usd)} note="AI usage estimate" tone="amber"/>
      </div>

      <div className="analytics-insights-grid">
        <AnalyticsPanel eyebrow="WHAT USERS ASK" title="Common questions" icon={MessageCircle}>
          {questions.length ? (
            <div className="question-list">
              {questions.map((item) => (
                <div className="question-row" key={item.question} title={item.question}>
                  <span>{item.question}</span>
                  <div className="question-bar"><i style={{ width: `${maxQuestionCount ? item.count / maxQuestionCount * 100 : 0}%` }}/></div>
                  <strong>{formatNumber(item.count)}</strong>
                </div>
              ))}
            </div>
          ) : <p className="analytics-empty">Questions will appear as conversations are recorded.</p>}
        </AnalyticsPanel>

        <AnalyticsPanel eyebrow="AI-EVALUATED" title="Sentiment distribution" icon={ThumbsUp}>
          <div className="sentiment-overview">
            <div
              className={`sentiment-donut ${sentimentTotal ? "" : "is-empty"}`}
              style={{ background: sentimentTotal
                ? `conic-gradient(#20a66b 0% ${happyPercent}%, #f2b83f ${happyPercent}% ${happyPercent + neutralPercent}%, #e35b68 ${happyPercent + neutralPercent}% 100%)`
                : undefined }}
              aria-label={`${formatNumber(sentimentTotal)} AI-evaluated responses`}
            >
              <span><strong>{formatNumber(sentimentTotal)}</strong><small>evaluations</small></span>
            </div>
            <div className="sentiment-legend">
              <div><i className="sentiment-green"/><span>Happy</span><strong>{sentimentTotal ? `${happyPercent.toFixed(0)}%` : "—"}</strong><small>{formatNumber(sentiment.happy)}</small></div>
              <div><i className="sentiment-yellow"/><span>Neutral</span><strong>{sentimentTotal ? `${neutralPercent.toFixed(0)}%` : "—"}</strong><small>{formatNumber(sentiment.neutral)}</small></div>
              <div><i className="sentiment-red"/><span>Unhappy</span><strong>{sentimentTotal ? `${unhappyPercent.toFixed(0)}%` : "—"}</strong><small>{formatNumber(sentiment.unhappy)}</small></div>
            </div>
          </div>
          <p className="analytics-footnote">AI sentiment is shown separately from user-submitted ratings.</p>
        </AnalyticsPanel>

        <AnalyticsPanel eyebrow="USER SIGNALS" title="Feedback coverage" icon={Activity}>
          <div className="feedback-source-summary">
            <div className="feedback-source-row">
              <div><span>Human feedback</span><strong>{formatNumber(feedbackItems.length)}</strong></div>
              <div className="feedback-source-track"><i className="human-source" style={{ width: `${humanPercent}%` }}/></div>
              <small>User-submitted ratings</small>
            </div>
            <div className="feedback-source-row">
              <div><span>AI evaluations</span><strong>{formatNumber(evaluatedCount)}</strong></div>
              <div className="feedback-source-track"><i className="ai-source" style={{ width: `${aiPercent}%` }}/></div>
              <small>Comments analyzed for sentiment</small>
            </div>
            <div className="feedback-satisfaction">
              <span>Human satisfaction</span>
              <strong>{analytics.human_feedback.satisfaction}%</strong>
            </div>
            <div className="feedback-satisfaction">
              <span>AI sentiment coverage</span>
              <strong>{feedbackItems.length ? `${aiCoverage.toFixed(0)}%` : "—"}</strong>
            </div>
          </div>
        </AnalyticsPanel>
      </div>

      <div className="analytics-detail-grid">
        <AnalyticsPanel eyebrow="COST CONTROL" title="Usage by AI operation" icon={Cpu}>
          {operationTotals.length ? (
            <div className="operation-list">
              {operationTotals.map((operation) => {
                const total = operation.input + operation.output;
                return (
                  <div className="operation-row" key={operation.name}>
                    <div className="operation-title">
                      <strong>{readableLabel(operation.name)}</strong>
                      <span>{formatNumber(operation.calls)} calls · {formatNumber(total)} tokens</span>
                    </div>
                    <div className="operation-bar"><i style={{ width: `${maxOperationTokens ? total / maxOperationTokens * 100 : 0}%` }}/></div>
                    <div className="operation-meta"><span>In {formatNumber(operation.input)} · Out {formatNumber(operation.output)}</span><strong>{formatCost(operation.cost)}</strong></div>
                  </div>
                );
              })}
            </div>
          ) : <p className="analytics-empty">No AI operations have been recorded.</p>}
          <p className="analytics-footnote">Costs are estimates; local Knowledge Base responses may not use AI tokens.</p>
        </AnalyticsPanel>

        <AnalyticsPanel eyebrow="LATEST SIGNALS" title="Recent feedback" icon={MessageCircle}>
          {recentFeedback.length ? (
            <div className="recent-feedback-list">
              {recentFeedback.map((item, index) => (
                <div className="recent-feedback-item" key={`${item.created_at}-${item.rating}-${index}`}>
                  <div className={`feedback-rating ${item.rating || "neutral"}`}>{readableLabel(item.rating || "unrated")}</div>
                  <div className="recent-feedback-copy">
                    <p title={item.human_comment?.trim() || undefined}>{item.human_comment?.trim() || "No written comment provided."}</p>
                    <span>{formatDate(item.created_at)} <i>·</i> AI: {readableLabel(item.ai_sentiment || "not evaluated")}</span>
                  </div>
                </div>
              ))}
            </div>
          ) : <p className="analytics-empty">User feedback will appear here when it is submitted.</p>}
        </AnalyticsPanel>
      </div>
    </section>
  );
}
