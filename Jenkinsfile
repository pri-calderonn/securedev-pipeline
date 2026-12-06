pipeline {
  agent any
  options { timestamps() }
  environment {
    IMAGE = 'taskapp'
    TAG   = "${env.BUILD_NUMBER}"
    NET   = 'devsecops'
  }
  stages {
    stage('Build') {
      steps { sh 'docker build -t $IMAGE:$TAG .' }
    }
    stage('Test') {
      steps {
        catchError(buildResult: 'UNSTABLE', stageResult: 'FAILURE') {
          sh 'docker run --rm $IMAGE:$TAG python -m pytest -q'
        }
      }
    }
    stage('SAST - Bandit') {
      steps {
        sh 'docker run --rm $IMAGE:$TAG bandit -r /app -x /app/tests,/app/conftest.py -f txt > bandit-report.txt || true'
        sh 'cat bandit-report.txt'
      }
    }
    stage('SCA - pip-audit') {
      steps {
        catchError(buildResult: 'UNSTABLE', stageResult: 'FAILURE') {
          sh '''
            set +e
            docker run --rm $IMAGE:$TAG pip-audit > pip-audit-report.txt 2>&1
            RC=$?
            cat pip-audit-report.txt
            exit $RC
          '''
        }
        echo 'SCA: reporte archivado'
      }
    }
    stage('Deploy') {
      steps {
        sh '''
          docker rm -f taskapp || true
          docker run -d --name taskapp --network $NET -p 5000:5000 $IMAGE:$TAG
          sleep 5
          curl -s -o /dev/null -w "HTTP %{http_code}" http://taskapp:5000/
        '''
      }
    }
    stage('DAST - OWASP ZAP') {
      steps {
        sh '''
          docker rm -f zap || true
          docker volume rm -f zap-wrk || true
          docker volume create zap-wrk
          docker run --rm -u root -v zap-wrk:/zap/wrk --entrypoint chmod ghcr.io/zaproxy/zaproxy:stable 777 /zap/wrk
          docker create --name zap --network $NET -v zap-wrk:/zap/wrk ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t http://taskapp:5000/login -r zap-report.html -I
          docker start -a zap || true
          docker cp zap:/zap/wrk/zap-report.html ./zap-report.html
          docker rm zap
        '''
      }
    }
  }
  post {
    always { archiveArtifacts artifacts: '*-report.*', allowEmptyArchive: true }
  }
}