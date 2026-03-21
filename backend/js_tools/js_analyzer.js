const { ESLint } = require("eslint");

async function analyze(code) {
    const lines = code.split("\n");
    const metrics = {
        total_lines: lines.length,
        functions: [],
        classes: [],
    };

    // Extremely strict but educational ESLint config (Flat Config for ESLint v9+)
    const eslint = new ESLint({
        overrideConfigFile: true,
        overrideConfig: [{
            languageOptions: {
                ecmaVersion: 2024,
                sourceType: "module",
            },
            rules: {
                "complexity": ["warn", 10],
                "max-lines-per-function": ["warn", 30],
                "max-depth": ["warn", 4],
                "no-magic-numbers": ["warn", { ignore: [0, 1, -1, 2, 10, 100], ignoreArrayIndexes: true }],
                "no-eval": "error",
                "no-implied-eval": "error",
                "no-new-func": "error",
                "no-unused-vars": "warn",
                "eqeqeq": "warn",
                "no-var": "warn",
                "prefer-const": "warn",
            }
        }]
    });

    try {
        const results = await eslint.lintText(code);
        const messages = results[0].messages;

        const report = {
            metrics: metrics,
            bugs: [],
            code_smells: [],
            security_issues: [],
        };

        messages.forEach(msg => {
            const rule = msg.ruleId;
            const severity = msg.severity === 2 ? 'high' : 'medium'; // 2=error, 1=warn

            const finding = {
                line: msg.line,
                column: msg.column,
                rule: rule,
                message: msg.message,
            };

            if (['no-eval', 'no-implied-eval', 'no-new-func'].includes(rule)) {
                report.security_issues.push(finding);
            } else if (['complexity', 'max-lines-per-function', 'max-depth', 'no-magic-numbers', 'no-unused-vars', 'eqeqeq', 'no-var', 'prefer-const'].includes(rule)) {
                report.code_smells.push(finding);
            } else if (msg.severity === 2) {
                // syntax errors, undef variables, etc.
                report.bugs.push(finding);
            } else {
                report.code_smells.push(finding);
            }
        });

        console.log(JSON.stringify({ status: "success", report: report }));
    } catch (error) {
        console.log(JSON.stringify({ status: "error", error: error.message }));
    }
}

// Read from stdin
let code = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", chunk => code += chunk);
process.stdin.on("end", () => analyze(code));
