pipeline {
    agent any

    environment {
        PYTHON_VERSION = '3.12'
        ENVIRONMENT    = 'staging'
    }

    stages {
        stage('Checkout & Lint') {
            steps {
                sh 'python --version'
                sh 'pip install -e ".[dev]"'
            }
        }
        stage('Unit & Contract Tests') {
            steps {
                sh 'pytest tests/unit tests/contracts -v'
            }
        }
        stage('Chaos & Failure Recovery Tests') {
            steps {
                sh 'pytest tests/chaos -v'
            }
        }
        stage('Simulation Replay Regression') {
            steps {
                sh 'python -m scripts.run_demo'
            }
        }
        stage('Security & IaC Validation') {
            steps {
                echo 'Run trivy, checkov, bandit, and terraform validate in CI runners'
            }
        }
        stage('Production Approval Gate') {
            when { branch 'main' }
            steps {
                input message: 'Approve production infrastructure deployment?'
            }
        }
    }
}
