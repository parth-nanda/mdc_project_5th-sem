import { useLang } from "../useLang";
import { ArrowRightIcon } from "./Icons";

export default function AgentWorkflow({ steps }) {
  const { t } = useLang();
  return (
    <div className="workflow">
      {steps.map((agent, index) => (
        <div className="workflow-step" key={agent}>
          <div className="workflow-step-top">
            <span className="workflow-num">{index + 1}</span>
            {index < steps.length - 1 && (
              <span className="workflow-arrow" aria-hidden="true">
                <ArrowRightIcon size={14} />
              </span>
            )}
          </div>
          <div className="workflow-label">
            {t(`agent.${agent}`) === `agent.${agent}` ? agent : t(`agent.${agent}`)}
          </div>
        </div>
      ))}
    </div>
  );
}
