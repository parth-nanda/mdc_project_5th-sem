import { useLang } from "../i18n";

export default function AgentWorkflow({ steps }) {
  const { t } = useLang();
  return (
    <div className="workflow">
      {steps.map((agent, index) => (
        <div className="workflow-step" key={agent}>
          <span>{index + 1}</span>
          {t(`agent.${agent}`) === `agent.${agent}` ? agent : t(`agent.${agent}`)}
        </div>
      ))}
    </div>
  );
}
