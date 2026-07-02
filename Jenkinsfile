// Jenkinsfile для QA Dashboard.
//
// Что делает:
//   1. Тянет код из git (по триггеру Jenkins).
//   2. Собирает Docker-образ qa-dashboard:<номер сборки>.
//   3. Останавливает старый контейнер (если был).
//   4. Запускает новый с пробросом порта и переменными окружения из Credentials.
//   5. Делает smoke-check, что /api/health отвечает 200.
//
// Где будет жить дашборд: на том агенте, где выполнится job.
// Адрес для команды: http://<имя-агента>:8000
//
// ВНИМАНИЕ — настройки перед первым запуском:
//   - В Jenkins → Manage Credentials заведите Secret Text с ID:
//       testit-token, testit-base-url, testit-project-id
//   - На агенте должен быть установлен Docker и пользователь jenkins
//     должен иметь к нему доступ (group docker).
//   - Если порт 8000 занят — поменяйте HOST_PORT ниже.

pipeline {
    agent any

    options {
        // не копим бесконечную историю
        buildDiscarder(logRotator(numToKeepStr: '10'))
        timestamps()
        timeout(time: 15, unit: 'MINUTES')
    }

    environment {
        IMAGE_NAME     = 'qa-dashboard'
        CONTAINER_NAME = 'qa-dashboard'
        HOST_PORT      = '8000'
        // папка на хосте, в которой переживёт перезапуски SQLite с тех-долгом и заметками
        DATA_VOLUME    = '/var/lib/qa-dashboard/data'
    }

    triggers {
        // пересобирать раз в день, чтобы подтянуть зависимости/правки;
        // плюс при пуше можно настроить webhook от GitLab / SCM polling
        pollSCM('H */6 * * *')
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
                sh 'ls -la'
            }
        }

        stage('Build image') {
            steps {
                sh '''
                    docker build \
                        --tag ${IMAGE_NAME}:${BUILD_NUMBER} \
                        --tag ${IMAGE_NAME}:latest \
                        .
                '''
            }
        }

        stage('Deploy') {
            steps {
                // забираем секреты из Jenkins Credentials в переменные окружения,
                // отдаём их в контейнер через -e и больше нигде не светим
                withCredentials([
                    string(credentialsId: 'testit-token',      variable: 'TESTIT_TOKEN'),
                    string(credentialsId: 'testit-base-url',   variable: 'TESTIT_BASE_URL'),
                    string(credentialsId: 'testit-project-id', variable: 'TESTIT_PROJECT_ID'),
                ]) {
                    sh '''
                        set -e

                        # папка для базы данных на хосте
                        sudo mkdir -p ${DATA_VOLUME} || mkdir -p ${DATA_VOLUME}

                        # снять старый контейнер, если был
                        docker rm -f ${CONTAINER_NAME} 2>/dev/null || true

                        # поднять новый
                        docker run -d \
                            --name ${CONTAINER_NAME} \
                            --restart unless-stopped \
                            -p ${HOST_PORT}:8000 \
                            -e TESTIT_BASE_URL="${TESTIT_BASE_URL}" \
                            -e TESTIT_TOKEN="${TESTIT_TOKEN}" \
                            -e TESTIT_PROJECT_ID="${TESTIT_PROJECT_ID}" \
                            -e FLAKY_WINDOW=5 \
                            -e RUNS_TAKE=2000 \
                            -e CACHE_TTL=120 \
                            -v ${DATA_VOLUME}:/app/data \
                            ${IMAGE_NAME}:${BUILD_NUMBER}
                    '''
                }
            }
        }

        stage('Smoke check') {
            steps {
                sh '''
                    # ждём, пока FastAPI поднимется (до 30 секунд)
                    for i in $(seq 1 30); do
                        if curl -fsS http://localhost:${HOST_PORT}/api/health > /tmp/health.json; then
                            echo "Health OK:"
                            cat /tmp/health.json
                            exit 0
                        fi
                        sleep 1
                    done
                    echo "Health check failed — последние логи контейнера:"
                    docker logs --tail 80 ${CONTAINER_NAME} || true
                    exit 1
                '''
            }
        }

        stage('Cleanup old images') {
            steps {
                // удаляем старые теги, кроме последних 5 и latest
                sh '''
                    docker images ${IMAGE_NAME} --format '{{.Tag}} {{.ID}}' \
                        | grep -v '^latest ' \
                        | sort -k1 -n -r \
                        | awk 'NR>5 {print $2}' \
                        | xargs -r docker rmi -f || true
                '''
            }
        }
    }

    post {
        success {
            echo "✅ Дашборд развёрнут: http://${env.NODE_NAME}:${HOST_PORT}"
        }
        failure {
            echo "❌ Сборка упала, контейнер мог не перезапуститься. Логи:"
            sh 'docker logs --tail 100 ${CONTAINER_NAME} || true'
        }
    }
}
